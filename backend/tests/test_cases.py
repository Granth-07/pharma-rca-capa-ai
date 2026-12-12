import pytest


@pytest.mark.asyncio
async def test_create_and_read_case(client):
    # 1. Create a case
    create_payload = {
        "title": "Uncontrolled Temperature Spike in R-102",
        "reference": "DEV-TEST-001",
        "severity": "CRITICAL"
    }
    res = await client.post("/api/v1/cases", json=create_payload)
    assert res.status_code == 201
    case_data = res.json()
    case_id = case_data["id"]
    assert case_data["reference"] == "DEV-TEST-001"
    assert case_data["status"] == "DRAFT"
    assert case_data["current_revision"] == 1
    assert case_data["intake"] is not None

    # 2. List cases
    res_list = await client.get("/api/v1/cases")
    assert res_list.status_code == 200
    cases = res_list.json()
    assert any(c["id"] == case_id for c in cases)

    # 3. Read specific case
    res_get = await client.get(f"/api/v1/cases/{case_id}")
    assert res_get.status_code == 200
    assert res_get.json()["id"] == case_id


@pytest.mark.asyncio
async def test_update_intake_and_audit(client):
    # Create case
    res = await client.post("/api/v1/cases", json={"title": "Intake Test Case"})
    case_id = res.json()["id"]

    # Patch intake
    patch_payload = {
        "problem_statement": "Exotherm observed during chlorination step",
        "product_name": "API Intermediate X",
        "batch_numbers": ["BAT-9001", "BAT-9002"],
        "reviewer_overrides": {"batch_numbers": "Corrected from batch records"}
    }
    res_patch = await client.patch(f"/api/v1/cases/{case_id}/intake", json=patch_payload)
    assert res_patch.status_code == 200
    intake = res_patch.json()
    assert intake["problem_statement"] == "Exotherm observed during chlorination step"
    assert "BAT-9001" in intake["batch_numbers"]

    # Check case revision incremented
    res_case = await client.get(f"/api/v1/cases/{case_id}")
    assert res_case.json()["current_revision"] == 2

    # Check audit events recorded
    res_events = await client.get(f"/api/v1/cases/{case_id}/events")
    assert res_events.status_code == 200
    events = res_events.json()
    assert len(events) >= 2
    assert any(e["event_type"] == "INTAKE_EDITED" for e in events)


@pytest.mark.asyncio
async def test_workflow_transitions(client):
    # Create case
    res = await client.post("/api/v1/cases", json={"title": "Transition Guard Test"})
    case_id = res.json()["id"]

    # Try to confirm intake before setting problem statement -> 422
    res_fail = await client.post(
        f"/api/v1/cases/{case_id}/transitions",
        json={"transition": "CONFIRM_INTAKE"}
    )
    assert res_fail.status_code == 422

    # Provide problem statement
    await client.patch(
        f"/api/v1/cases/{case_id}/intake",
        json={"problem_statement": "Reactor cooling failed"}
    )

    # Now confirm intake -> 200
    res_ok = await client.post(
        f"/api/v1/cases/{case_id}/transitions",
        json={"transition": "CONFIRM_INTAKE", "rationale": "Verified by quality lead"}
    )
    assert res_ok.status_code == 200
    assert res_ok.json()["current_status"] == "IN_INVESTIGATION"

    # Try to close case from IN_INVESTIGATION -> 422
    res_invalid = await client.post(
        f"/api/v1/cases/{case_id}/transitions",
        json={"transition": "CLOSE_CASE"}
    )
    assert res_invalid.status_code == 422
