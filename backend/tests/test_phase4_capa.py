import pytest
import uuid
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_capa_generation_and_cross_case_guard(client: AsyncClient):
    # Case A
    ref_a = f"DEV-TEST-P4-A-{uuid.uuid4().hex[:6].upper()}"
    res_a = await client.post("/api/v1/cases", json={"reference": ref_a, "title": "CAPA Case A"})
    case_a_id = res_a.json()["id"]

    # Ingest evidence, prefill intake, and confirm primary cause
    await client.post(
        f"/api/v1/cases/{case_a_id}/sources",
        data={"filename": "note.txt", "paste_content": "Cooling valve CV-102 binding at 20% travel."}
    )
    ev_res = await client.get(f"/api/v1/cases/{case_a_id}/evidence")
    p_id = ev_res.json()[0]["passage_id"]
    ev_id = ev_res.json()[0]["id"]
    await client.patch(f"/api/v1/cases/{case_a_id}/evidence/{ev_id}", json={"qualification_status": "QUALIFIED"})

    hypo_res = await client.post(
        f"/api/v1/cases/{case_a_id}/hypotheses",
        json={"method": "FISHBONE", "category": "MACHINES", "statement": "Cooling valve CV-102 binding"}
    )
    h_a_id = hypo_res.json()["id"]
    await client.post(
        f"/api/v1/cases/{case_a_id}/hypotheses/{h_a_id}/evidence",
        json={"passage_id": p_id, "link_type": "SUPPORTS"}
    )
    await client.post(
        f"/api/v1/cases/{case_a_id}/hypotheses/{h_a_id}/confirm",
        json={"is_primary_cause": True, "rationale": "Confirmed by qualified DCS log."}
    )

    # Run LangGraph CAPA generation
    ai_run = await client.post(f"/api/v1/cases/{case_a_id}/ai-runs", json={"stage": "CAPA"})
    assert ai_run.status_code == 201
    capa_prop = ai_run.json()["structured_output"]
    assert "actions" in capa_prop
    assert len(capa_prop["actions"]) >= 3
    action_types = [a["action_type"] for a in capa_prop["actions"]]
    assert "CONTAINMENT" in action_types
    assert "CORRECTIVE" in action_types
    assert "PREVENTIVE" in action_types

    # Verify drafted actions in database
    capa_list_res = await client.get(f"/api/v1/cases/{case_a_id}/capa")
    assert capa_list_res.status_code == 200
    actions = capa_list_res.json()
    assert len(actions) >= 3

    # Case B - Cross-case hypothesis link guard
    ref_b = f"DEV-TEST-P4-B-{uuid.uuid4().hex[:6].upper()}"
    res_b = await client.post("/api/v1/cases", json={"reference": ref_b, "title": "CAPA Case B"})
    case_b_id = res_b.json()["id"]

    # Attempt to create CAPA in Case B referencing Case A's hypothesis
    cross_res = await client.post(
        f"/api/v1/cases/{case_b_id}/capa",
        json={
            "hypothesis_id": h_a_id,
            "action_type": "CORRECTIVE",
            "title": "Cross-case CAPA attempt",
            "description": "Should fail",
            "priority": "HIGH"
        }
    )
    assert cross_res.status_code == 422
    assert "Cross-case hypothesis linking is strictly prohibited" in cross_res.json()["detail"]


@pytest.mark.asyncio
async def test_capa_lifecycle_approval_and_closure_gates(client: AsyncClient):
    case_ref = f"DEV-TEST-P4-GATE-{uuid.uuid4().hex[:6].upper()}"
    res = await client.post("/api/v1/cases", json={"reference": case_ref, "title": "CAPA Closure Gate Test"})
    case_id = res.json()["id"]

    # Ingest and confirm
    await client.post(
        f"/api/v1/cases/{case_id}/sources",
        data={"filename": "obs.txt", "paste_content": "Reactor 102 cooling valve CV-102 mechanical binding."}
    )
    ev_res = await client.get(f"/api/v1/cases/{case_id}/evidence")
    p_id = ev_res.json()[0]["passage_id"]
    ev_id = ev_res.json()[0]["id"]
    await client.patch(f"/api/v1/cases/{case_id}/evidence/{ev_id}", json={"qualification_status": "QUALIFIED"})

    hypo_res = await client.post(
        f"/api/v1/cases/{case_id}/hypotheses",
        json={"method": "FISHBONE", "category": "MACHINES", "statement": "Cooling valve CV-102 binding"}
    )
    h_id = hypo_res.json()["id"]
    await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{h_id}/evidence",
        json={"passage_id": p_id, "link_type": "SUPPORTS"}
    )
    await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{h_id}/confirm",
        json={"is_primary_cause": True, "rationale": "Confirmed."}
    )

    # 1. Create a DRAFT action without owner and due date
    act_res = await client.post(
        f"/api/v1/cases/{case_id}/capa",
        json={
            "hypothesis_id": h_id,
            "action_type": "CORRECTIVE",
            "title": "Replace valve diaphragm and recalibrate",
            "description": "Clean pilot assembly and execute stroke verification.",
            "priority": "CRITICAL"
        }
    )
    assert act_res.status_code == 201
    act_id = act_res.json()["id"]

    # 2. Gate Check: Attempt APPROVE_CAPA transition without owner/due date -> 422
    appr_fail = await client.post(f"/api/v1/cases/{case_id}/transitions", json={"transition": "APPROVE_CAPA"})
    assert appr_fail.status_code == 422
    assert "requires an explicit assigned owner and due date" in appr_fail.json()["detail"]

    # Assign owner and due date
    await client.patch(
        f"/api/v1/cases/{case_id}/capa/{act_id}",
        json={"owner_name": "Evelyn Reed", "due_date": "2026-11-20"}
    )

    # 3. Transition: APPROVE_CAPA succeeds
    appr_succ = await client.post(f"/api/v1/cases/{case_id}/transitions", json={"transition": "APPROVE_CAPA"})
    assert appr_succ.status_code == 200
    assert appr_succ.json()["current_status"] == "CAPA_APPROVED"

    # Action status is now APPROVED
    act_chk = await client.get(f"/api/v1/cases/{case_id}/capa")
    assert act_chk.json()[0]["status"] == "APPROVED"

    # 4. Gate Check: Marking COMPLETED without implementation evidence -> 422
    comp_fail = await client.patch(
        f"/api/v1/cases/{case_id}/capa/{act_id}",
        json={"status": "COMPLETED", "implementation_evidence": "   "}
    )
    assert comp_fail.status_code == 422
    assert "requires documented implementation evidence" in comp_fail.json()["detail"]

    # Complete with implementation evidence
    comp_succ = await client.patch(
        f"/api/v1/cases/{case_id}/capa/{act_id}",
        json={
            "status": "COMPLETED",
            "implementation_evidence": "Work order WO-2026-994 executed. Positioner diaphragm replaced, calibrated 0-100% stroke with 0.2% error."
        }
    )
    assert comp_succ.status_code == 200
    assert comp_succ.json()["status"] == "COMPLETED"
    assert comp_succ.json()["completed_at"] is not None

    # 5. Gate Check: Verifying without effectiveness outcome -> 422
    ver_fail = await client.patch(
        f"/api/v1/cases/{case_id}/capa/{act_id}",
        json={"status": "VERIFIED", "effectiveness_outcome": "PENDING"}
    )
    assert ver_fail.status_code == 422
    assert "requires an effectiveness outcome of PASS or FAIL" in ver_fail.json()["detail"]

    # 6. Effectiveness Outcome: FAIL blocks case closure!
    ver_fail_outcome = await client.patch(
        f"/api/v1/cases/{case_id}/capa/{act_id}",
        json={"status": "VERIFIED", "effectiveness_outcome": "FAIL", "reviewer_notes": "Recurrence of valve stickiness during batch 89."}
    )
    assert ver_fail_outcome.status_code == 200
    assert ver_fail_outcome.json()["effectiveness_outcome"] == "FAIL"

    # Attempt to close case -> BLOCKED
    close_blocked = await client.post(f"/api/v1/cases/{case_id}/transitions", json={"transition": "CLOSE_CASE"})
    assert close_blocked.status_code == 422
    assert "Failed effectiveness requires follow-up CAPA and blocks case closure" in close_blocked.json()["detail"]

    # 7. Follow-up resolution: Review outcome changed to PASS after follow-up verification
    ver_pass_outcome = await client.patch(
        f"/api/v1/cases/{case_id}/capa/{act_id}",
        json={"status": "VERIFIED", "effectiveness_outcome": "PASS", "reviewer_notes": "10 consecutive batches completed with zero valve modulation faults."}
    )
    assert ver_pass_outcome.status_code == 200

    # 8. Close case succeeds
    close_succ = await client.post(f"/api/v1/cases/{case_id}/transitions", json={"transition": "CLOSE_CASE"})
    assert close_succ.status_code == 200
    assert close_succ.json()["current_status"] == "CLOSED"

    # 9. Verify full chronological timeline
    events_res = await client.get(f"/api/v1/cases/{case_id}/events")
    assert events_res.status_code == 200
    events = events_res.json()
    assert len(events) >= 6
    event_types = [e["event_type"] for e in events]
    assert "WORKFLOW_CLOSE_CASE" in event_types
    assert "WORKFLOW_APPROVE_CAPA" in event_types
    assert "CAPA_ACTION_CREATED" in event_types
