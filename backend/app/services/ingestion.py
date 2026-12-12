import io
import re
import hashlib
import email
from email import policy
from typing import List, Dict, Any, Tuple
from pypdf import PdfReader


class IngestionError(Exception):
    def __init__(self, message: str, code: str = "INVALID_FILE"):
        self.message = message
        self.code = code
        super().__init__(message)


def parse_text_content(filename: str, text: str) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    if not text or not text.strip():
        raise IngestionError("The uploaded text document is empty.", code="EMPTY_FILE")

    lines = text.strip().splitlines()
    passages = []
    current_block = []
    start_line = 1

    for idx, line in enumerate(lines, start=1):
        line_str = line.strip()
        if not line_str:
            if current_block:
                block_text = " ".join(current_block)
                passages.append({
                    "passage_index": len(passages) + 1,
                    "page_number": None,
                    "start_line": start_line,
                    "end_line": idx - 1,
                    "text_content": block_text,
                    "locator_hash": hashlib.md5(f"{start_line}:{idx-1}:{block_text}".encode()).hexdigest()
                })
                current_block = []
            start_line = idx + 1
        else:
            current_block.append(line_str)

    if current_block:
        block_text = " ".join(current_block)
        passages.append({
            "passage_index": len(passages) + 1,
            "page_number": None,
            "start_line": start_line,
            "end_line": len(lines),
            "text_content": block_text,
            "locator_hash": hashlib.md5(f"{start_line}:{len(lines)}:{block_text}".encode()).hexdigest()
        })

    metadata = {
        "format": "TXT",
        "total_lines": len(lines),
        "total_passages": len(passages),
        "char_count": len(text)
    }
    return metadata, passages


def parse_pdf_content(filename: str, content_bytes: bytes) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    if not content_bytes:
        raise IngestionError("The uploaded PDF file is empty.", code="EMPTY_FILE")

    try:
        reader = PdfReader(io.BytesIO(content_bytes))
    except Exception as e:
        raise IngestionError(f"Failed to parse PDF: {str(e)}", code="CORRUPT_PDF")

    if reader.is_encrypted:
        raise IngestionError(
            "This PDF is encrypted or password-protected. Please replace the file with an unencrypted copy or paste the text directly.",
            code="ENCRYPTED_PDF"
        )

    passages = []
    total_extracted_chars = 0
    pages_count = len(reader.pages)

    for page_idx, page in enumerate(reader.pages, start=1):
        try:
            page_text = page.extract_text() or ""
        except Exception:
            page_text = ""

        total_extracted_chars += len(page_text.strip())
        lines = page_text.splitlines()
        current_block = []
        start_line = 1

        for l_idx, line in enumerate(lines, start=1):
            line_str = line.strip()
            if not line_str:
                if current_block:
                    block_text = " ".join(current_block)
                    passages.append({
                        "passage_index": len(passages) + 1,
                        "page_number": page_idx,
                        "start_line": start_line,
                        "end_line": l_idx - 1,
                        "text_content": block_text,
                        "locator_hash": hashlib.md5(f"p{page_idx}:{start_line}:{l_idx-1}:{block_text}".encode()).hexdigest()
                    })
                    current_block = []
                start_line = l_idx + 1
            else:
                current_block.append(line_str)

        if current_block:
            block_text = " ".join(current_block)
            passages.append({
                "passage_index": len(passages) + 1,
                "page_number": page_idx,
                "start_line": start_line,
                "end_line": len(lines),
                "text_content": block_text,
                "locator_hash": hashlib.md5(f"p{page_idx}:{start_line}:{len(lines)}:{block_text}".encode()).hexdigest()
            })

    if total_extracted_chars < 30:
        raise IngestionError(
            "Scanned or image-only PDF detected (no machine-readable text found). Please paste a verified transcription or upload a text PDF.",
            code="SCANNED_PDF"
        )

    metadata = {
        "format": "PDF",
        "total_pages": pages_count,
        "total_passages": len(passages),
        "char_count": total_extracted_chars
    }
    return metadata, passages


def strip_html_tags(html_str: str) -> str:
    # Convert <br>, <p>, </div> to newlines
    text = re.sub(r'<(br|p|/p|div|/div|tr|/tr)\s*/?>', '\n', html_str, flags=re.IGNORECASE)
    # Strip all other HTML tags
    text = re.sub(r'<[^>]+>', ' ', text)
    # Unescape common HTML entities
    text = text.replace('&nbsp;', ' ').replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&quot;', '"')
    return re.sub(r'\n\s*\n', '\n\n', text).strip()


def parse_email_content(filename: str, content_bytes: bytes) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    if not content_bytes:
        raise IngestionError("The uploaded .eml file is empty.", code="EMPTY_FILE")

    try:
        msg = email.message_from_bytes(content_bytes, policy=policy.default)
    except Exception as e:
        raise IngestionError(f"Failed to parse email message: {str(e)}", code="CORRUPT_EMAIL")

    headers = {
        "subject": msg.get("Subject", "Untitled Email"),
        "from": msg.get("From", "Unknown"),
        "to": msg.get("To", "Unknown"),
        "date": msg.get("Date", ""),
        "message_id": msg.get("Message-ID", "")
    }

    # Extract body: prefer plain text, fall back to inert converted HTML
    body_text = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            cdispo = str(part.get("Content-Disposition", ""))
            if "attachment" in cdispo:
                continue
            if ctype == "text/plain":
                payload = part.get_payload(decode=True)
                if payload:
                    body_text = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
                    break
                
        if not body_text:
            for part in msg.walk():
                if part.get_content_type() == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        raw_html = payload.decode(part.get_content_charset() or "utf-8", errors="replace")
                        body_text = strip_html_tags(raw_html)
                        break
    else:
        ctype = msg.get_content_type()
        payload = msg.get_payload(decode=True)
        if payload:
            raw_content = payload.decode(msg.get_content_charset() or "utf-8", errors="replace")
            if ctype == "text/html":
                body_text = strip_html_tags(raw_content)
            else:
                body_text = raw_content

    if not body_text.strip():
        # Use headers as minimal content if body is blank
        body_text = f"Subject: {headers['subject']}\nFrom: {headers['from']}\nDate: {headers['date']}"

    # Combine headers and body into structured text
    header_block = f"EMAIL HEADERS:\nSubject: {headers['subject']}\nFrom: {headers['from']}\nTo: {headers['to']}\nDate: {headers['date']}"
    full_email_text = f"{header_block}\n\nBODY:\n{body_text}"

    metadata, passages = parse_text_content(filename, full_email_text)
    metadata["format"] = "EML"
    metadata["headers"] = headers
    metadata["subject"] = headers.get("subject", "")
    metadata["from"] = headers.get("from", "")

    return metadata, passages


def ingest_file(filename: str, content_bytes: bytes, max_size_mb: int = 15) -> Tuple[str, Dict[str, Any], List[Dict[str, Any]]]:
    # Check size limit
    if len(content_bytes) > max_size_mb * 1024 * 1024:
        raise IngestionError(
            f"File size exceeds the {max_size_mb}MB limit. Please upload a smaller excerpt or document.",
            code="OVERSIZED_FILE"
        )

    fn_lower = filename.lower()
    if fn_lower.endswith(".pdf"):
        metadata, passages = parse_pdf_content(filename, content_bytes)
        source_type = "PDF"
    elif fn_lower.endswith(".eml") or fn_lower.endswith(".msg"):
        metadata, passages = parse_email_content(filename, content_bytes)
        source_type = "EMAIL"
    elif fn_lower.endswith(".txt") or fn_lower.endswith(".log") or fn_lower.endswith(".csv"):
        text = content_bytes.decode("utf-8", errors="replace")
        metadata, passages = parse_text_content(filename, text)
        source_type = "TEXT_NOTE"
    else:
        raise IngestionError(
            f"Unsupported file format '{filename}'. Supported formats are text PDF (.pdf), Email (.eml), and plain text (.txt, .log).",
            code="UNSUPPORTED_FORMAT"
        )

    return source_type, metadata, passages
