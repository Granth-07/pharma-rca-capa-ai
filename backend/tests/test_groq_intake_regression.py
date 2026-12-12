import pytest
from unittest.mock import patch
from pydantic import ValidationError
from httpx import AsyncClient

from backend.app.services.ai_graph import ExtractedIntakeDraft
from backend.app.schemas import CaseIntakeResponse


def test_groq_invalid_response_shape_validation():
    """
    Regression test for the exact Groq response shape that broke rehearsal:
    - Invented field names like 'batch_id', 'pressure', 'unit'
    - Array values in field_citations instead of single passage-ID strings
    """
    raw_invalid_groq_response = {
        "batch_id": "BAT-2026-FD17",
        "unit": "API Isolation Bay 1",
        "deviation_type": "Pressure and Flow Deviation",
        "deviation_date": "2026-11-07",
        "deviation_time": "09:42 UTC",
        "pressure": "3.1 bar(g)",
        "normal_pressure_range": "1.5-2.0 bar(g)",
        "upper_pressure_limit": "2.5 bar(g)",
        "flow_rate": "3 L/min",
        "flow_rate_drop": "12 to 3 L/min",
        "action_taken": "stopped feed pump, isolated FD-04",
        "pre_use_flow_check": "missing",
        "filter_medium_inspected": "no",
        "pressure_transmitter_inspected": "no",
        "batch_quality_impact": "unknown",
        "field_citations": {
            "batch_id": ["e312889e-d62b-4fda-946f-0a270e4483b7"],
            "unit": ["e312889e-d62b-4fda-946f-0a270e4483b7"],
            "pressure": ["e312889e-d62b-4fda-946f-0a270e4483b7"],
            "flow_rate": ["e312889e-d62b-4fda-946f-0a270e4483b7"]
        }
    }

    # 1. Direct validation against ExtractedIntakeDraft MUST fail
    with pytest.raises(ValidationError) as exc_info:
        ExtractedIntakeDraft.model_validate(raw_invalid_groq_response)

    errors = exc_info.value.errors()
    assert len(errors) > 0
    # Confirm field_citations validation error caught the array or invalid field
    citation_errors = [e for e in errors if "field_citations" in str(e["loc"])]
    assert len(citation_errors) > 0


def test_case_intake_response_sanitizes_array_citations():
    """
    Verify CaseIntakeResponse sanitizes legacy array citations to strings,
    preventing 500 Internal Server Error when opening existing cases.
    """
    legacy_dirty_citations = {
        "batch_id": ["e312889e-d62b-4fda-946f-0a270e4483b7"],
        "pressure": ["e312889e-d62b-4fda-946f-0a270e4483b7"],
        "equipment_id": "e312889e-d62b-4fda-946f-0a270e4483b7"
    }

    resp = CaseIntakeResponse.model_validate({
        "id": "test-intake-id",
        "case_id": "test-case-id",
        "updated_at": "2026-11-07T12:00:00Z",
        "field_citations": legacy_dirty_citations
    })

    assert isinstance(resp.field_citations["batch_id"], str)
    assert resp.field_citations["batch_id"] == "e312889e-d62b-4fda-946f-0a270e4483b7"
    assert resp.field_citations["equipment_id"] == "e312889e-d62b-4fda-946f-0a270e4483b7"


@pytest.mark.asyncio
async def test_intake_route_rejects_invalid_draft_and_preserves_case(client: AsyncClient):
    """
    Verify that if AI extraction returns an unvalidated / corrupt shape:
    1. The intake route returns a clear HTTP 422 error.
    2. The existing case and intake draft are preserved without corruption.
    """
    # Create test case
    create_resp = await client.post("/api/v1/cases", json={
        "title": "Preserved Case Title",
        "reference": "DEV-PRESERVED-9999",
        "severity": "MAJOR"
    })
    assert create_resp.status_code == 201
    case_id = create_resp.json()["id"]

    # Ingest a source passage
    await client.post(
        f"/api/v1/cases/{case_id}/sources",
        data={
            "filename": "shift_notes.txt",
            "paste_content": "Filter Dryer FD-04 pressure excursion during batch BAT-2026-FD17."
        }
    )

    raw_invalid_groq_response = {
        "batch_id": "BAT-2026-FD17",
        "pressure": "3.1 bar(g)",
        "field_citations": {
            "batch_id": ["e312889e-d62b-4fda-946f-0a270e4483b7"]
        }
    }

    # Mock extraction returning the invalid shape
    with patch(
        "backend.app.routes.ai_runs.run_intake_extraction",
        return_value={"extracted_draft": raw_invalid_groq_response, "is_mock": False, "error": None}
    ):
        ai_resp = await client.post(f"/api/v1/cases/{case_id}/ai-runs", json={"stage": "INTAKE"})
        # Must return 422 Unprocessable Entity
        assert ai_resp.status_code == 422
        err_detail = ai_resp.json()["detail"]
        assert "validation failed" in err_detail.lower()

    # Verify the existing case was completely preserved
    case_resp = await client.get(f"/api/v1/cases/{case_id}")
    assert case_resp.status_code == 200
    case_data = case_resp.json()
    assert case_data["reference"] == "DEV-PRESERVED-9999"
    assert case_data["title"] == "Preserved Case Title"
    # Citations not corrupted
    assert case_data["intake"]["field_citations"] == {}


@pytest.mark.asyncio
async def test_rehearsal_case_detail_loads_successfully(client: AsyncClient):
    """
    Verify rehearsal case DEV-FD04-REHEARSAL-36789 detail API returns 200 OK (not 500).
    """
    cases_resp = await client.get("/api/v1/cases?search=DEV-FD04-REHEARSAL-36789")
    assert cases_resp.status_code == 200
    cases = cases_resp.json()
    if cases:
        rehearsal_case = cases[0]
        detail_resp = await client.get(f"/api/v1/cases/{rehearsal_case['id']}")
        assert detail_resp.status_code == 200
        data = detail_resp.json()
        assert data["reference"] == "DEV-FD04-REHEARSAL-36789"
        assert isinstance(data["intake"]["field_citations"], dict)
        for k, v in data["intake"]["field_citations"].items():
            assert isinstance(v, str), f"Citation for {k} must be string, got {type(v)}"
