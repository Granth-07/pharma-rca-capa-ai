import os
import pytest
from httpx import AsyncClient

FIXTURES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "fixtures", "synthetic"))


@pytest.mark.asyncio
async def test_phase2_api_workflow(client: AsyncClient):
        # 1. Create a fresh test case
        create_resp = await client.post("/api/v1/cases", json={
            "title": "Phase 2 Automated Verification Case",
            "reference": "DEV-PHASE2-TEST-001",
            "severity": "CRITICAL"
        })
        assert create_resp.status_code == 201
        case_data = create_resp.json()
        case_id = case_data["id"]

        # 2. Ingest PDF Batch Record
        pdf_path = os.path.join(FIXTURES_DIR, "deviation_batch_record.pdf")
        with open(pdf_path, "rb") as f:
            pdf_bytes = f.read()
        pdf_upload = await client.post(
            f"/api/v1/cases/{case_id}/sources",
            files={"file": ("deviation_batch_record.pdf", pdf_bytes, "application/pdf")}
        )
        assert pdf_upload.status_code == 201
        pdf_res = pdf_upload.json()
        assert pdf_res["source_type"] == "PDF"
        assert len(pdf_res["passages"]) >= 1

        # 3. Ingest Email (.eml)
        eml_path = os.path.join(FIXTURES_DIR, "deviation_email.eml")
        with open(eml_path, "rb") as f:
            eml_bytes = f.read()
        eml_upload = await client.post(
            f"/api/v1/cases/{case_id}/sources",
            files={"file": ("deviation_email.eml", eml_bytes, "message/rfc822")}
        )
        assert eml_upload.status_code == 201
        eml_res = eml_upload.json()
        assert eml_res["source_type"] == "EMAIL"

        # 4. Ingest Pasted Text Note
        paste_upload = await client.post(
            f"/api/v1/cases/{case_id}/sources",
            data={
                "filename": "shift_operator_note.txt",
                "paste_content": "Shift note: Checked cooling bypass. Operator observed pressure drop at 14:20 UTC."
            }
        )
        assert paste_upload.status_code == 201
        paste_res = paste_upload.json()
        assert paste_res["source_type"] == "TEXT_NOTE"

        # 5. Verify GET /sources lists all 3 ingested sources
        sources_list = await client.get(f"/api/v1/cases/{case_id}/sources")
        assert sources_list.status_code == 200
        sources = sources_list.json()
        assert len(sources) == 3

        # 6. Run AI Extraction (Stage INTAKE)
        ai_run = await client.post(
            f"/api/v1/cases/{case_id}/ai-runs",
            json={"stage": "INTAKE"}
        )
        assert ai_run.status_code == 201
        run_data = ai_run.json()
        assert run_data["status"] == "COMPLETED"
        assert run_data["structured_output"] is not None
        assert "DEV-2026-001" in run_data["structured_output"]["deviation_ref"]
        assert "BAT-2026-X88" in run_data["structured_output"]["batch_numbers"]

        # 7. Check intake draft updated on case
        get_case = await client.get(f"/api/v1/cases/{case_id}")
        assert get_case.status_code == 200
        case_loaded = get_case.json()
        assert case_loaded["intake"]["batch_numbers"] == ["BAT-2026-X88"]
        assert case_loaded["intake"]["equipment_id"] is not None
        assert case_loaded["intake"]["field_citations"] != {}

        # 8. Test Reviewer Manual Override Preservation
        # Reviewer manually changes equipment to custom tag
        patch_intake = await client.patch(
            f"/api/v1/cases/{case_id}/intake",
            json={
                "equipment_id": "CUSTOM-REACTOR-R102-REV",
                "reviewer_overrides": {"equipment_id": "Reviewer manual lock"}
            }
        )
        assert patch_intake.status_code == 200

        # Re-run AI Extraction: verify reviewer override is PRESERVED!
        re_run = await client.post(
            f"/api/v1/cases/{case_id}/ai-runs",
            json={"stage": "INTAKE"}
        )
        assert re_run.status_code == 201
        get_case_again = await client.get(f"/api/v1/cases/{case_id}")
        assert get_case_again.json()["intake"]["equipment_id"] == "CUSTOM-REACTOR-R102-REV"

        # 9. Test Follow-up Natural Language Patch
        patch_run = await client.post(
            f"/api/v1/cases/{case_id}/ai-runs",
            json={
                "stage": "PATCH",
                "follow_up_prompt": "Change batch number to BAT-2026-X89 and step to Step 5 - Secondary Isolation"
            }
        )
        assert patch_run.status_code == 201
        patch_output = patch_run.json()["structured_output"]
        assert patch_output["patch_fields"]["batch_numbers"] == ["BAT-2026-X89"]

        # Apply the proposed patch
        apply_res = await client.post(
            f"/api/v1/cases/{case_id}/apply-patch",
            json={
                "patch_fields": patch_output["patch_fields"],
                "explanation": patch_output["explanation"]
            }
        )
        assert apply_res.status_code == 200
        assert apply_res.json()["batch_numbers"] == ["BAT-2026-X89"]
        assert "batch_numbers" in apply_res.json()["reviewer_overrides"]

        # 10. Test Different-Incident Safeguard
        # Create a second case with a distinct reference
        case2_res = await client.post("/api/v1/cases", json={
            "title": "Safeguard Verification Case",
            "reference": "DEV-PHASE2-TEST-DIFF-002"
        })
        case2_id = case2_res.json()["id"]
        # A different-incident check needs an established active equipment context.
        await client.patch(f"/api/v1/cases/{case2_id}/intake", json={"equipment_id": "Reactor R-102"})

        # Ingest different-incident PDF describing Fluid Bed Dryer FD-201
        dryer_path = os.path.join(FIXTURES_DIR, "different_incident_dryer.pdf")
        with open(dryer_path, "rb") as f:
            dryer_bytes = f.read()
        await client.post(
            f"/api/v1/cases/{case2_id}/sources",
            files={"file": ("different_incident_dryer.pdf", dryer_bytes, "application/pdf")}
        )

        ai_run_diff = await client.post(
            f"/api/v1/cases/{case2_id}/ai-runs",
            json={"stage": "INTAKE"}
        )
        assert ai_run_diff.status_code == 201
        diff_output = ai_run_diff.json()["structured_output"]
        assert diff_output["is_different_incident"] is True
        assert diff_output["conflict_reason"] is not None
