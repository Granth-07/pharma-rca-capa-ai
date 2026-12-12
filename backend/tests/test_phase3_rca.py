import pytest
import uuid
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_evidence_qualification_lifecycle(client: AsyncClient):
    # 1. Create a distinct case
    case_ref = f"DEV-TEST-P3-{uuid.uuid4().hex[:6].upper()}"
    res = await client.post("/api/v1/cases", json={"reference": case_ref, "title": "P3 Qualification Test"})
    assert res.status_code == 201
    case = res.json()
    case_id = case["id"]

    # 2. Add a text source
    src_res = await client.post(
        f"/api/v1/cases/{case_id}/sources",
        data={"filename": "reactor_log.txt", "paste_content": "Cooling valve CV-102 failed to modulate beyond 20% travel."}
    )
    assert src_res.status_code == 201

    # 3. List evidence
    ev_res = await client.get(f"/api/v1/cases/{case_id}/evidence")
    assert ev_res.status_code == 200
    evidence_list = ev_res.json()
    assert len(evidence_list) >= 1
    ev_item = evidence_list[0]
    assert ev_item["qualification_status"] == "PENDING"
    ev_id = ev_item["id"]

    # 4. Attempt exclusion without reason -> expect 422
    fail_excl = await client.patch(
        f"/api/v1/cases/{case_id}/evidence/{ev_id}",
        json={"qualification_status": "EXCLUDED", "exclusion_reason": None}
    )
    assert fail_excl.status_code == 422

    # 5. Exclusion with reason -> expect 200
    succ_excl = await client.patch(
        f"/api/v1/cases/{case_id}/evidence/{ev_id}",
        json={"qualification_status": "EXCLUDED", "exclusion_reason": "Out of calibration period."}
    )
    assert succ_excl.status_code == 200
    assert succ_excl.json()["qualification_status"] == "EXCLUDED"
    assert succ_excl.json()["exclusion_reason"] == "Out of calibration period."

    # 6. Reopen and qualify
    succ_qual = await client.patch(
        f"/api/v1/cases/{case_id}/evidence/{ev_id}",
        json={"qualification_status": "QUALIFIED", "reliability_rationale": "Verified against calibrated DCS loop."}
    )
    assert succ_qual.status_code == 200
    assert succ_qual.json()["qualification_status"] == "QUALIFIED"


@pytest.mark.asyncio
async def test_cross_case_evidence_guard(client: AsyncClient):
    # Case A
    ref_a = f"DEV-TEST-P3-A-{uuid.uuid4().hex[:4].upper()}"
    res_a = await client.post("/api/v1/cases", json={"reference": ref_a, "title": "Case A"})
    case_a_id = res_a.json()["id"]
    src_a = await client.post(
        f"/api/v1/cases/{case_a_id}/sources",
        data={"filename": "case_a_note.txt", "paste_content": "Reactor 101 normal operating conditions."}
    )
    passage_a_id = src_a.json()["passages"][0]["id"]

    # Case B
    ref_b = f"DEV-TEST-P3-B-{uuid.uuid4().hex[:4].upper()}"
    res_b = await client.post("/api/v1/cases", json={"reference": ref_b, "title": "Case B"})
    case_b_id = res_b.json()["id"]

    # Create hypothesis in Case B
    hypo_res = await client.post(
        f"/api/v1/cases/{case_b_id}/hypotheses",
        json={"method": "FISHBONE", "category": "MACHINES", "statement": "Dryer bearing failure"}
    )
    hypo_b_id = hypo_res.json()["id"]

    # Attempt to link Case A's passage into Case B's hypothesis -> must be rejected with 422
    link_cross = await client.post(
        f"/api/v1/cases/{case_b_id}/hypotheses/{hypo_b_id}/evidence",
        json={"passage_id": passage_a_id, "link_type": "SUPPORTS"}
    )
    assert link_cross.status_code in [422, 404]
    assert "Cross-case citations and evidence links are strictly prohibited" in link_cross.json()["detail"]


@pytest.mark.asyncio
async def test_hypothesis_confirmation_rules_and_re_review_flagging(client: AsyncClient):
    case_ref = f"DEV-TEST-P3-CONF-{uuid.uuid4().hex[:6].upper()}"
    res = await client.post("/api/v1/cases", json={"reference": case_ref, "title": "Confirmation Rules Test"})
    case_id = res.json()["id"]

    # Ingest 2 records: one supporting, one contradictory
    src_sup = await client.post(
        f"/api/v1/cases/{case_id}/sources",
        data={"filename": "valve_inspection.txt", "paste_content": "Physical inspection: cooling valve CV-102 seized."}
    )
    sup_passage_id = src_sup.json()["passages"][0]["id"]

    src_con = await client.post(
        f"/api/v1/cases/{case_id}/sources",
        data={"filename": "operator_log.txt", "paste_content": "Operator log states valve movement felt smooth at start of shift."}
    )
    con_passage_id = src_con.json()["passages"][0]["id"]

    # Get evidence assessment IDs
    ev_res = await client.get(f"/api/v1/cases/{case_id}/evidence")
    ev_list = ev_res.json()
    sup_ev = next(e for e in ev_list if e["passage_id"] == sup_passage_id)
    con_ev = next(e for e in ev_list if e["passage_id"] == con_passage_id)

    # Create hypothesis
    hypo_res = await client.post(
        f"/api/v1/cases/{case_id}/hypotheses",
        json={"method": "FISHBONE", "category": "MACHINES", "statement": "Mechanical binding of CV-102"}
    )
    hypo_id = hypo_res.json()["id"]

    # Rule 1 Check: Attempt to confirm without any linked evidence -> 422
    cf1 = await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{hypo_id}/confirm",
        json={"is_primary_cause": True, "rationale": "I think this is the cause."}
    )
    assert cf1.status_code == 422
    assert "QUALIFIED supporting evidence" in cf1.json()["detail"]

    # Link supporting evidence while it is still PENDING
    await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{hypo_id}/evidence",
        json={"passage_id": sup_passage_id, "link_type": "SUPPORTS"}
    )

    # Rule 2 Check: Attempt to confirm with PENDING evidence -> 422
    cf2 = await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{hypo_id}/confirm",
        json={"is_primary_cause": True, "rationale": "Supported by pending note."}
    )
    assert cf2.status_code == 422
    assert "QUALIFIED supporting evidence" in cf2.json()["detail"]

    # Qualify supporting evidence
    await client.patch(
        f"/api/v1/cases/{case_id}/evidence/{sup_ev['id']}",
        json={"qualification_status": "QUALIFIED"}
    )

    # Rule 3 Check: Attempt to confirm without rationale -> 422
    cf3 = await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{hypo_id}/confirm",
        json={"is_primary_cause": True, "rationale": "   "}
    )
    assert cf3.status_code == 422
    assert "documented reviewer rationale" in cf3.json()["detail"]

    # Link contradictory evidence
    await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{hypo_id}/evidence",
        json={"passage_id": con_passage_id, "link_type": "CONTRADICTS"}
    )

    # Rule 4 Check: Contradiction present without disposition -> 422
    cf4 = await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{hypo_id}/confirm",
        json={"is_primary_cause": True, "rationale": "Everything looks good to me."}
    )
    assert cf4.status_code == 422
    assert "contradictory evidence must be explicitly addressed" in cf4.json()["detail"]

    # Rule 5 Check: Provide rationale addressing contradiction -> Successful confirmation!
    cf5 = await client.post(
        f"/api/v1/cases/{case_id}/hypotheses/{hypo_id}/confirm",
        json={
            "is_primary_cause": True,
            "rationale": "Physical inspection confirmed stem seizure; the operator's prior manual stroke check occurred before thermal expansion induced binding.",
            "contradiction_disposition": "Refuted prior shift observation based on post-exotherm disassembly."
        }
    )
    assert cf5.status_code == 200
    confirmed_hypo = cf5.json()
    assert confirmed_hypo["status"] == "CONFIRMED"
    assert confirmed_hypo["is_primary_cause"] is True
    assert confirmed_hypo["needs_re_review"] is False

    # Check case status transitioned to RCA_REVIEWED
    case_check = await client.get(f"/api/v1/cases/{case_id}")
    assert case_check.json()["status"] == "RCA_REVIEWED"

    # Re-review Flagging Check: Change supporting evidence qualification to EXCLUDED
    reopen_ev = await client.patch(
        f"/api/v1/cases/{case_id}/evidence/{sup_ev['id']}",
        json={"qualification_status": "EXCLUDED", "exclusion_reason": "Inspection report found to belong to R-101 not R-102."}
    )
    assert reopen_ev.status_code == 200

    # Fetch hypothesis again: it must now be flagged with needs_re_review = True
    hypo_after_reopen = await client.get(f"/api/v1/cases/{case_id}/hypotheses")
    h_item = next(h for h in hypo_after_reopen.json() if h["id"] == hypo_id)
    assert h_item["needs_re_review"] is True


@pytest.mark.asyncio
async def test_langgraph_rca_generation(client: AsyncClient):
    case_ref = f"DEV-TEST-P3-AI-{uuid.uuid4().hex[:6].upper()}"
    res = await client.post("/api/v1/cases", json={"reference": case_ref, "title": "AI RCA Generation Test"})
    case_id = res.json()["id"]

    # Add evidence
    await client.post(
        f"/api/v1/cases/{case_id}/sources",
        data={
            "filename": "batch_deviation.txt",
            "paste_content": "Reaction temperature escalated to 42.5°C because cooling valve CV-102 failed to modulate beyond 20% travel."
        }
    )

    # Run RCA AI generation
    ai_run_res = await client.post(f"/api/v1/cases/{case_id}/ai-runs", json={"stage": "RCA"})
    assert ai_run_res.status_code == 201
    run_data = ai_run_res.json()
    assert run_data["stage"] == "RCA"
    assert run_data["status"] == "COMPLETED"
    output = run_data["structured_output"]
    assert "five_whys" in output
    assert "fishbone" in output
    assert 1 <= len(output["five_whys"]) <= 5
    assert len(output["fishbone"]) >= 6

    # Verify hypotheses were populated in database
    hypo_list = await client.get(f"/api/v1/cases/{case_id}/hypotheses")
    assert hypo_list.status_code == 200
    hypos = hypo_list.json()
    assert len(hypos) >= 7

    # Check 5 Whys structure
    five_whys_hypos = [h for h in hypos if h["method"] == "FIVE_WHYS"]
    assert 1 <= len(five_whys_hypos) <= 5
    # Stop where evidence ends, rather than manufacturing five causal answers.
    assert five_whys_hypos[-1]["open_checks"]
    assert all(h["status"] != "CONFIRMED" for h in five_whys_hypos)

    # Check Fishbone 6Ms
    fishbone_hypos = [h for h in hypos if h["method"] == "FISHBONE"]
    categories = {h["category"] for h in fishbone_hypos}
    assert {"MACHINES", "METHODS", "MATERIALS", "MEASUREMENT", "PEOPLE", "ENVIRONMENT"}.issubset(categories)


@pytest.mark.asyncio
async def test_inconclusive_investigation_action(client: AsyncClient):
    case_ref = f"DEV-TEST-P3-INCONC-{uuid.uuid4().hex[:6].upper()}"
    res = await client.post("/api/v1/cases", json={"reference": case_ref, "title": "Inconclusive RCA Test"})
    case_id = res.json()["id"]

    # Attempt without rationale -> 422
    fail_res = await client.post(
        f"/api/v1/cases/{case_id}/rca/inconclusive",
        json={"rationale": "  "}
    )
    assert fail_res.status_code == 422

    # Success with rationale
    succ_res = await client.post(
        f"/api/v1/cases/{case_id}/rca/inconclusive",
        json={
            "rationale": "Root cause inconclusive pending external vendor metallurgical analysis of valve stem.",
            "containment_verification_plan": "Continue manual bypass line priming before every batch."
        }
    )
    assert succ_res.status_code == 200
    data = succ_res.json()
    assert data["status"] == "INCONCLUSIVE"
    assert "metallurgical analysis" in data["rationale"]

    # Verify case remains in IN_INVESTIGATION
    case_res = await client.get(f"/api/v1/cases/{case_id}")
    assert case_res.json()["status"] == "IN_INVESTIGATION"
