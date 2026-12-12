import os

def create_simple_pdf(filename: str, title: str, paragraphs: list[str]):
    """Creates a strictly valid PDF 1.4 text document with page numbers."""
    stream_content = "BT\n/F1 12 Tf\n14.4 TL\n72 720 Td\n"
    stream_content += f"({title}) Tj T*\nT*\n"
    for p in paragraphs:
        # Escape parenthesis
        escaped = p.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        # Split into ~80 character chunks for text wrapping
        words = escaped.split(" ")
        line = ""
        for w in words:
            if len(line) + len(w) + 1 > 75:
                stream_content += f"({line}) Tj T*\n"
                line = w
            else:
                line = f"{line} {w}".strip()
        if line:
            stream_content += f"({line}) Tj T*\n"
        stream_content += "T*\n"
    stream_content += "ET\n"

    stream_bytes = stream_content.encode("latin-1")
    stream_len = len(stream_bytes)

    objects = []
    # Obj 1: Catalog
    objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    # Obj 2: Pages
    objects.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    # Obj 3: Page
    objects.append(b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n")
    # Obj 4: Contents
    obj4_header = f"4 0 obj\n<< /Length {stream_len} >>\nstream\n".encode("latin-1")
    obj4_footer = b"\nendstream\nendobj\n"
    objects.append(obj4_header + stream_bytes + obj4_footer)
    # Obj 5: Font
    objects.append(b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

    # Build PDF
    pdf_data = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"
    offsets = []
    for obj in objects:
        offsets.append(len(pdf_data))
        pdf_data += obj

    xref_offset = len(pdf_data)
    pdf_data += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1")
    for off in offsets:
        pdf_data += f"{off:010d} 00000 n \n".encode("latin-1")

    pdf_data += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("latin-1")

    os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
    with open(filename, "wb") as f:
        f.write(pdf_data)
    print(f"Created PDF: {filename} ({len(pdf_data)} bytes)")


if __name__ == "__main__":
    out_dir = os.path.dirname(__file__)

    # 1. Primary Batch Record PDF
    create_simple_pdf(
        os.path.join(out_dir, "deviation_batch_record.pdf"),
        "PHARMA-SYNTH MANUFACTURING BATCH DEVIATION RECORD",
        [
            "Deviation Reference: DEV-2026-001 | Date: 2026-11-04 14:15 UTC",
            "Manufacturing Facility: Bay 2 Active Pharmaceutical Ingredient Facility",
            "Product: Atorvastatin Calcium Trihydrate Intermediate (Code: API-ATV-01)",
            "Batch Number: BAT-2026-X88 | Lot Size: 450 kg | Step: Step 4 - Catalytic Coupling",
            "Equipment Identifier: Synthesis Reactor R-102 and Cooling Control Valve CV-102",
            "Description of Discrepancy: During metered addition of reagent B, reactor core temperature elevated rapidly from 34.8C setpoint to an observed peak of 42.5C, violating critical process limit (38.0C max). Automated DCS alarm triggered exotherm warning.",
            "Immediate Containment Actions: Addition of catalyst halted at 14:16 UTC. Secondary chilled brine bypass valve manually engaged by lead operator. Reactor internal temperature stabilized to 24.2C within 15 minutes. Batch isolated in reactor under nitrogen blanket pending QA disposition.",
            "Missing Information at Intake: Secondary RTD transmitter TT-102B calibration records and pneumatic actuator pressure logs are currently pending maintenance retrieval."
        ]
    )

    # 2. Different-Incident PDF (Different unit, different API, different problem)
    create_simple_pdf(
        os.path.join(out_dir, "different_incident_dryer.pdf"),
        "DEVIATION REPORT - DRYING OPERATIONS",
        [
            "Deviation Reference: DEV-2026-009 | Date: 2026-11-02 08:30 UTC",
            "Manufacturing Facility: Finishing and Drying Suite 4",
            "Product: Metformin Hydrochloride Pure (Code: API-MET-03)",
            "Batch Number: BAT-2026-D04 | Equipment Identifier: Fluid Bed Dryer FD-201",
            "Description of Discrepancy: Relative humidity sensor in exhaust air duct of Fluid Bed Dryer FD-201 failed calibration check during final drying cycle, reading 12% above reference hygrometer.",
            "Immediate Containment Actions: Drying cycle paused. Batch BAT-2026-D04 held inside dryer chamber under dehumidified air flow."
        ]
    )

    # 3. Scanned Mock PDF (Empty stream / no extractable text)
    with open(os.path.join(out_dir, "scanned_mock.pdf"), "wb") as f:
        # A minimal PDF containing an empty page with 0 text
        pdf_empty = (
            b"%PDF-1.4\n"
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] >> endobj\n"
            b"xref\n0 4\n0000000000 65535 f \n0000000009 00000 n \n0000000052 00000 n \n0000000105 00000 n \n"
            b"trailer << /Size 4 /Root 1 0 R >>\nstartxref\n178\n%%EOF\n"
        )
        f.write(pdf_empty)
    print("Created scanned mock PDF: scanned_mock.pdf")
