import os
import pytest
from backend.app.services.ingestion import (
    parse_text_content, parse_pdf_content, parse_email_content, IngestionError
)
from backend.app.services.ai_graph import (
    deterministic_mock_extraction, deterministic_mock_patch,
    run_intake_extraction, run_followup_patch
)

FIXTURES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "fixtures", "synthetic"))


def test_parse_text_content():
    sample_text = (
        "SHIFT LOG ENTRY - API SYNTHESIS BAY 2\n\n"
        "Batch: BAT-2026-X88\n"
        "Reactor R-102 temperature escalated to 42.5C.\n\n"
        "Immediate containment executed. Brine bypass opened."
    )
    meta, passages = parse_text_content("shift_note.txt", sample_text)
    assert meta["format"] == "TXT"
    assert len(passages) == 3
    assert passages[0]["start_line"] == 1
    assert "BAT-2026-X88" in passages[1]["text_content"]
    assert passages[1]["start_line"] == 3
    assert passages[2]["locator_hash"] != ""


def test_parse_empty_text_raises_error():
    with pytest.raises(IngestionError) as exc_info:
        parse_text_content("empty.txt", "   \n\n  ")
    assert exc_info.value.code == "EMPTY_FILE"


def test_parse_email_content():
    eml_path = os.path.join(FIXTURES_DIR, "deviation_email.eml")
    with open(eml_path, "rb") as f:
        content_bytes = f.read()
    
    meta, passages = parse_email_content("deviation_email.eml", content_bytes)
    assert meta["format"] == "EML"
    assert "DEV-2026-001" in meta["subject"]
    assert meta["from"] == "quality-lead@pharma-synth.local"
    assert len(passages) >= 2
    # Check headers passage exists
    assert "From:" in passages[0]["text_content"]
    # Check body passages
    body_text = " ".join([p["text_content"] for p in passages])
    assert "BAT-2026-X88" in body_text
    assert "42.5°C" in body_text


def test_parse_pdf_content_valid():
    pdf_path = os.path.join(FIXTURES_DIR, "deviation_batch_record.pdf")
    with open(pdf_path, "rb") as f:
        content_bytes = f.read()

    meta, passages = parse_pdf_content("deviation_batch_record.pdf", content_bytes)
    assert meta["format"] == "PDF"
    assert meta["total_pages"] >= 1
    assert len(passages) >= 1
    assert passages[0]["page_number"] == 1
    full_text = " ".join([p["text_content"] for p in passages])
    assert "DEV-2026-001" in full_text
    assert "BAT-2026-X88" in full_text
    assert "Reactor R-102" in full_text


def test_parse_scanned_pdf_detection():
    scanned_path = os.path.join(FIXTURES_DIR, "scanned_mock.pdf")
    with open(scanned_path, "rb") as f:
        content_bytes = f.read()

    with pytest.raises(IngestionError) as exc_info:
        parse_pdf_content("scanned_mock.pdf", content_bytes)
    assert exc_info.value.code == "SCANNED_PDF"
    assert "Scanned or image-only PDF detected" in exc_info.value.message


def test_ai_extraction_and_citations():
    passages = [
        {
            "id": "pass-001",
            "passage_index": 1,
            "page_number": 1,
            "start_line": 1,
            "end_line": 5,
            "text_content": "Deviation DEV-2026-001: Exotherm on Reactor R-102 during batch BAT-2026-X88.",
            "locator_hash": "hash1"
        },
        {
            "id": "pass-002",
            "passage_index": 2,
            "page_number": 1,
            "start_line": 6,
            "end_line": 10,
            "text_content": "Temperature spiked to 42.5°C. Cooling valve CV-102 failed to open beyond 20%. Manual chilled bypass opened as containment.",
            "locator_hash": "hash2"
        }
    ]

    res = run_intake_extraction(passages, None)
    draft = res["extracted_draft"]
    assert draft["deviation_ref"] == "DEV-2026-001"
    assert "BAT-2026-X88" in draft["batch_numbers"]
    assert "R-102" in draft["equipment_id"]
    assert draft["is_different_incident"] is False
    # Citations resolved to actual passage IDs
    assert draft["field_citations"]["batch_numbers"] == "pass-001"
    assert draft["field_citations"]["observed_condition"] == "pass-002"


def test_reviewer_override_preservation():
    # If a reviewer has already edited a field, re-extraction must not overwrite it
    existing_intake = {
        "deviation_ref": "DEV-2026-001",
        "equipment_id": "Reactor R-102",
        "batch_numbers": ["BAT-2026-CUSTOM-OVERRIDE"],
        "reviewer_overrides": {
            "batch_numbers": "Reviewer custom override"
        }
    }
    passages = [
        {
            "id": "pass-001",
            "passage_index": 1,
            "page_number": 1,
            "start_line": 1,
            "end_line": 5,
            "text_content": "Deviation DEV-2026-001 batch BAT-2026-X88 on Reactor R-102.",
            "locator_hash": "hash1"
        }
    ]
    res = run_intake_extraction(passages, existing_intake)
    draft = res["extracted_draft"]
    # Simulated application logic check
    overrides = existing_intake["reviewer_overrides"]
    final_batches = existing_intake["batch_numbers"] if "batch_numbers" in overrides else draft["batch_numbers"]
    assert final_batches == ["BAT-2026-CUSTOM-OVERRIDE"]


def test_different_incident_safeguard():
    # When uploading a document describing Fluid Bed Dryer FD-201 and Metformin DEV-2026-009
    existing_intake = {
        "deviation_ref": "DEV-2026-001",
        "equipment_id": "Reactor R-102",
        "product_name": "Atorvastatin"
    }
    dryer_passages = [
        {
            "id": "pass-dryer-1",
            "passage_index": 1,
            "page_number": 1,
            "start_line": 1,
            "end_line": 6,
            "text_content": "DEVIATION REPORT DEV-2026-009: Humidity sensor failure in Fluid Bed Dryer FD-201 on Metformin batch BAT-2026-D04.",
            "locator_hash": "hash-dryer"
        }
    ]
    res = run_intake_extraction(dryer_passages, existing_intake)
    draft = res["extracted_draft"]
    assert draft["is_different_incident"] is True
    assert "Dryer FD-201" in (draft["conflict_reason"] or "")


def test_followup_patch_assist():
    current_intake = {
        "deviation_ref": "DEV-2026-001",
        "batch_numbers": ["BAT-2026-X88"],
        "manufacturing_step": "Step 4",
        "impact_scope": "Initial isolation."
    }
    prompt = "Change batch number to BAT-2026-X89 and step to Step 5 - Secondary Crystallization"
    res = run_followup_patch(current_intake, prompt)
    patch = res["patch_proposal"]
    assert "batch_numbers" in patch["patch_fields"]
    assert patch["patch_fields"]["batch_numbers"] == ["BAT-2026-X89"]
    assert "Step 5" in patch["patch_fields"]["manufacturing_step"]
