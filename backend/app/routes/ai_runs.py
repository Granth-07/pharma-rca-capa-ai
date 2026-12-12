import uuid
import hashlib
import json
from starlette.concurrency import run_in_threadpool
import time
from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.core.config import settings
from backend.app.models import Case, CaseIntake, Passage, AiRun, EvidenceAssessment, Hypothesis, HypothesisEvidenceLink, CapaAction, AuditEvent
from backend.app.schemas import AiRunCreate, AiRunResponse
from backend.app.services.audit import record_audit_event
from backend.app.services.ai_graph import (
    ExtractedIntakeDraft,
    run_intake_extraction,
    run_followup_patch,
    run_rca_generation,
    run_capa_generation
)

from backend.app.services.review_policy import guard_case_write

router = APIRouter(dependencies=[Depends(guard_case_write)], prefix="/cases/{case_id}", tags=["AI Runs"])




async def execute_ai(db, case, stage, function, *args):
    result = await run_in_threadpool(function, *args)
    if result.get("error"):
        run = AiRun(id=str(uuid.uuid4()), case_id=case.id, stage=stage,
                    input_revision=case.current_revision - 1, status="FAILED",
                    model_name=settings.GROQ_MODEL, prompt_version="v2.0",
                    error_message=result["error"], raw_request={"stage": stage},
                    raw_response={"is_mock": False}, structured_output=None)
        db.add(run)
        await record_audit_event(db, case_id=case.id, event_type="AI_RUN_FAILED",
                                 delta={"run_id": run.id, "stage": stage, "code": result["error"]},
                                 note="Live AI unavailable or output invalid. Saved work is unchanged; retry or continue manual review.")
        await db.commit()
        raise HTTPException(503, "Live AI could not complete this request (" + result["error"] + "). Saved work is unchanged; retry or continue manually.")
    return result

@router.post("/ai-runs", response_model=AiRunResponse, status_code=status.HTTP_201_CREATED)
async def create_ai_run(
    case_id: str,
    req: AiRunCreate,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(
        select(Case).where(Case.id == case_id).options(selectinload(Case.intake))
    )
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    request_key = request.headers.get("Idempotency-Key")
    fingerprint = hashlib.sha256(json.dumps(req.model_dump(), sort_keys=True).encode()).hexdigest()
    if request_key:
        if not 8 <= len(request_key) <= 128:
            raise HTTPException(422, "Idempotency-Key must contain 8 to 128 characters.")
        previous = (await db.execute(select(AiRun).where(AiRun.case_id == case_id, AiRun.stage == req.stage))).scalars().all()
        for prior in previous:
            if (prior.raw_request or {}).get("request_key") == request_key:
                if prior.raw_request.get("fingerprint") != fingerprint:
                    raise HTTPException(409, "Idempotency-Key was already used for different input.")
                return prior

    if not case.intake:
        case.intake = CaseIntake(id=str(uuid.uuid4()), case_id=case_id)
        db.add(case.intake)

    current_intake_dict = {
        "deviation_ref": case.intake.deviation_ref,
        "title": case.intake.title,
        "event_timestamp": case.intake.event_timestamp,
        "reporting_area": case.intake.reporting_area,
        "product_name": case.intake.product_name,
        "batch_numbers": case.intake.batch_numbers or [],
        "manufacturing_step": case.intake.manufacturing_step,
        "equipment_id": case.intake.equipment_id,
        "expected_condition": case.intake.expected_condition,
        "observed_condition": case.intake.observed_condition,
        "problem_statement": case.intake.problem_statement,
        "impact_scope": case.intake.impact_scope,
        "immediate_containment": case.intake.immediate_containment,
        "missing_information": case.intake.missing_information or [],
        "conflicting_values": case.intake.conflicting_values or [],
        "field_citations": case.intake.field_citations or {},
        "reviewer_overrides": case.intake.reviewer_overrides or {}
    }

    if req.stage in {"INTAKE", "PATCH"} and case.status != "DRAFT":
        raise HTTPException(409, "Reopen intake before requesting intake changes to reviewed work.")

    if req.stage == "INTAKE":
        passage_res = await db.execute(
            select(Passage).where(Passage.case_id == case_id).order_by(Passage.created_at)
        )
        passages = passage_res.scalars().all()
        passages_data = [
            {
                "id": p.id,
                "passage_index": p.passage_index,
                "page_number": p.page_number,
                "start_line": p.start_line,
                "end_line": p.end_line,
                "text_content": p.text_content,
                "locator_hash": p.locator_hash
            }
            for p in passages
        ]

        start_t = time.time()
        ai_res = await execute_ai(db, case, "INTAKE", run_intake_extraction, passages_data, current_intake_dict)
        duration_ms = max(1, int((time.time() - start_t) * 1000))
        extracted = ai_res.get("extracted_draft")
        is_mock = ai_res.get("is_mock", False)
        error = ai_res.get("error")
        model_name = settings.GROQ_MODEL if not is_mock else "deterministic-mock-v1"

        if error or not extracted:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"AI intake extraction validation failed: {error or 'Empty extraction output'}"
            )

        # Validate extracted draft strictly against schema before persisting
        try:
            validated_draft = ExtractedIntakeDraft.model_validate(extracted)
        except Exception as val_err:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"AI intake draft validation failed: {val_err}"
            )

        validated_dict = validated_draft.model_dump()

        # Apply validated draft respecting reviewer overrides - persist ONLY validated draft
        overrides = case.intake.reviewer_overrides or {}
        fields_to_update = [
            "deviation_ref", "title", "event_timestamp", "reporting_area",
            "product_name", "batch_numbers", "manufacturing_step", "equipment_id",
            "expected_condition", "observed_condition", "problem_statement",
            "impact_scope", "immediate_containment"
        ]

        if not validated_dict.get("is_different_incident"):
            for f in fields_to_update:
                if f not in overrides and validated_dict.get(f) is not None:
                    setattr(case.intake, f, validated_dict[f])

            if validated_dict.get("field_citations"):
                case.intake.field_citations = validated_dict["field_citations"]
            if validated_dict.get("missing_information"):
                case.intake.missing_information = validated_dict["missing_information"]
            if validated_dict.get("conflicting_values"):
                case.intake.conflicting_values = validated_dict["conflicting_values"]

            if "deviation_ref" not in overrides and validated_dict.get("deviation_ref"):
                case.reference = validated_dict["deviation_ref"]
            if "title" not in overrides and validated_dict.get("title"):
                case.title = validated_dict["title"]

    

        run = AiRun(
            id=str(uuid.uuid4()),
            case_id=case_id,
            stage="INTAKE",
            input_revision=case.current_revision - 1,
            status="COMPLETED",
            model_name=model_name,
            prompt_version="v2.0",
            execution_time_ms=duration_ms,
            raw_request={"stage": "INTAKE", "passages_count": len(passages_data), "request_key": request_key, "fingerprint": fingerprint},
            raw_response={"is_mock": is_mock, "model": model_name, "status": "COMPLETED"},
            structured_output=extracted
        )
        db.add(run)

        await record_audit_event(
            db,
            case_id=case_id,
            event_type="AI_RUN_EXECUTED",
            delta={
                "run_id": run.id,
                "stage": "INTAKE",
                "model": model_name,
                "is_mock": is_mock,
                "is_different_incident": extracted.get("is_different_incident", False)
            },
            note="Executed LangGraph AI extraction and prefilled intake draft"
        )

        await db.commit()
        await db.refresh(run)
        return run

    elif req.stage == "PATCH":
        start_t = time.time()
        ai_res = await execute_ai(db, case, "PATCH", run_followup_patch, current_intake_dict, req.follow_up_prompt or "")
        duration_ms = max(1, int((time.time() - start_t) * 1000))
        patch_proposal = ai_res["patch_proposal"]
        is_mock = ai_res["is_mock"]
        model_name = settings.GROQ_MODEL if not is_mock else "deterministic-mock-v1"

        run = AiRun(
            id=str(uuid.uuid4()),
            case_id=case_id,
            stage="PATCH",
            input_revision=case.current_revision - 1,
            status="COMPLETED",
            model_name=model_name,
            prompt_version="v2.0",
            execution_time_ms=duration_ms,
            raw_request={"stage": "PATCH", "follow_up_prompt": req.follow_up_prompt, "request_key": request_key, "fingerprint": fingerprint},
            raw_response={"is_mock": is_mock, "model": model_name},
            structured_output=patch_proposal
        )
        db.add(run)

        await record_audit_event(
            db,
            case_id=case_id,
            event_type="AI_RUN_EXECUTED",
            delta={"run_id": run.id, "stage": "PATCH", "model": model_name, "is_mock": is_mock},
            note=f"Proposed patch for prompt: {(req.follow_up_prompt or "")[:100]}"
        )

        await db.commit()
        await db.refresh(run)
        return run

    elif req.stage == "RCA":
        # Fetch evidence assessments with passages
        ev_res = await db.execute(
            select(EvidenceAssessment)
            .where(EvidenceAssessment.case_id == case_id)
            .options(selectinload(EvidenceAssessment.passage))
        )
        evidence_items = []
        for ev in ev_res.scalars().all():
            evidence_items.append({
                "id": ev.id,
                "passage_id": ev.passage_id,
                "qualification_status": ev.qualification_status,
                "text_content": ev.passage.text_content if ev.passage else ""
            })

        start_t = time.time()
        ai_res = await execute_ai(db, case, "RCA", run_rca_generation, current_intake_dict, evidence_items)
        duration_ms = max(1, int((time.time() - start_t) * 1000))
        rca_proposal = ai_res["rca_proposal"]
        is_mock = ai_res["is_mock"]
        model_name = settings.GROQ_MODEL if not is_mock else "deterministic-mock-v1"

        # Check existing hypotheses
        existing_hypo_res = await db.execute(
            select(Hypothesis).where(Hypothesis.case_id == case_id)
        )
        existing_hypotheses = existing_hypo_res.scalars().all()

        # If no hypotheses exist yet in DB, populate with drafted candidates
        if not existing_hypotheses:
            all_drafts = rca_proposal.get("five_whys", []) + rca_proposal.get("fishbone", [])
            for draft in all_drafts:
                hypo = Hypothesis(
                    id=str(uuid.uuid4()),
                    case_id=case_id,
                    method=draft["method"],
                    category=draft["category"],
                    statement=draft["statement"],
                    status=draft.get("status") if draft.get("status") in {"OPEN", "SUPPORTED", "RULED_OUT"} else "OPEN",
                    is_primary_cause=False,  # Human reviewer owns cause confirmation
                    needs_re_review=False,
                    rationale=draft.get("rationale"),
                    open_checks=draft.get("open_checks", []),
                    order_index=draft.get("order_index", 0)
                )
                db.add(hypo)

                links = list(draft.get("linked_evidence", []))
                has_supporting_link = False
                seen_passages = set()
                for link in links:
                    pid = link.get("passage_id")
                    link_type = link.get("link_type")
                    if pid and pid not in seen_passages and link_type in {"SUPPORTS", "CONTRADICTS", "CONTEXTUAL"}:
                        # Verify passage exists in DB
                        p_check = await db.execute(select(Passage).where(Passage.id == pid, Passage.case_id == case_id))
                        if p_check.scalar_one_or_none():
                            ev_link = HypothesisEvidenceLink(
                                id=str(uuid.uuid4()),
                                hypothesis_id=hypo.id,
                                passage_id=pid,
                                link_type=link_type
                            )
                            db.add(ev_link)
                            seen_passages.add(pid)
                            has_supporting_link |= link_type == "SUPPORTS"

                if hypo.status == "SUPPORTED" and not has_supporting_link:
                    hypo.status = "OPEN"
                    hypo.open_checks = [*(hypo.open_checks or []), "Reviewer must link supporting evidence; no valid supporting citation was supplied."]

    

        run = AiRun(
            id=str(uuid.uuid4()),
            case_id=case_id,
            stage="RCA",
            input_revision=case.current_revision - 1,
            status="COMPLETED",
            model_name=model_name,
            prompt_version="v2.0",
            execution_time_ms=duration_ms,
            raw_request={"stage": "RCA", "evidence_count": len(evidence_items), "request_key": request_key, "fingerprint": fingerprint},
            raw_response={"is_mock": is_mock, "model": model_name},
            structured_output=rca_proposal
        )
        db.add(run)

        await record_audit_event(
            db,
            case_id=case_id,
            event_type="AI_RUN_EXECUTED",
            delta={"run_id": run.id, "stage": "RCA", "model": model_name, "is_mock": is_mock},
            note="Executed LangGraph AI RCA generation for 5 Whys and Fishbone"
        )

        await db.commit()
        await db.refresh(run)
        return run

    elif req.stage == "CAPA":
        # Load confirmed hypotheses
        hypo_res = await db.execute(
            select(Hypothesis).where(Hypothesis.case_id == case_id)
        )
        all_hypos = hypo_res.scalars().all()
        if any(h.needs_re_review for h in all_hypos):
            raise HTTPException(status_code=422, detail="Resolve hypothesis re-review before generating CAPA.")
        confirmed_causes = [
            {
                "id": h.id,
                "statement": h.statement,
                "category": h.category,
                "method": h.method,
                "is_primary_cause": h.is_primary_cause,
                "status": h.status,
                "rationale": h.rationale
            }
            for h in all_hypos
            if h.status == "CONFIRMED" and not h.needs_re_review
        ]

        # Check if case was documented as inconclusive in events
        inconc_res = await db.execute(
            select(AuditEvent).where(
                AuditEvent.case_id == case_id,
                AuditEvent.event_type == "RCA_MARKED_INCONCLUSIVE"
            )
        )
        is_inconclusive = bool(inconc_res.scalars().first())

        start_t = time.time()
        ai_res = await execute_ai(db, case, "CAPA", run_capa_generation, current_intake_dict, confirmed_causes, is_inconclusive)
        duration_ms = max(1, int((time.time() - start_t) * 1000))
        capa_proposal = ai_res["capa_proposal"]
        is_mock = ai_res["is_mock"]
        model_name = settings.GROQ_MODEL if not is_mock else "deterministic-mock-v1"

        # Check existing CAPA actions
        existing_capa_res = await db.execute(
            select(CapaAction).where(CapaAction.case_id == case_id)
        )
        existing_actions = existing_capa_res.scalars().all()

        # If no CAPA actions exist yet, create drafts from proposal
        created_actions_data = []
        if not existing_actions:
            for act_data in capa_proposal.get("actions", []):
                h_id = act_data.get("hypothesis_id")
                # Verify hypothesis exists in this case
                if h_id:
                    h_chk = await db.execute(select(Hypothesis).where(Hypothesis.id == h_id, Hypothesis.case_id == case_id))
                    if not h_chk.scalar_one_or_none():
                        h_id = None

                new_act = CapaAction(
                    id=str(uuid.uuid4()),
                    case_id=case_id,
                    hypothesis_id=h_id,
                    action_type=act_data.get("action_type", "CORRECTIVE"),
                    title=act_data.get("title", "CAPA Action"),
                    description=act_data.get("description", ""),
                    rationale=act_data.get("rationale", ""),
                    owner_role=act_data.get("owner_role", "Quality Assurance"),
                    owner_name=act_data.get("owner_name", None),
                    due_date=act_data.get("due_date", None),
                    priority=act_data.get("priority", "MEDIUM"),
                    verification_metric=act_data.get("verification_metric"),
                    verification_target=act_data.get("verification_target"),
                    effectiveness_window_days=act_data.get("effectiveness_window_days", 30),
                    status="DRAFT",
                    effectiveness_outcome="PENDING"
                )
                db.add(new_act)
                created_actions_data.append({
                    "id": new_act.id,
                    "title": new_act.title,
                    "action_type": new_act.action_type
                })

    

        run = AiRun(
            id=str(uuid.uuid4()),
            case_id=case_id,
            stage="CAPA",
            input_revision=case.current_revision - 1,
            status="COMPLETED",
            model_name=model_name,
            prompt_version="v2.0",
            execution_time_ms=duration_ms,
            raw_request={"stage": "CAPA", "confirmed_causes_count": len(confirmed_causes), "is_inconclusive": is_inconclusive, "request_key": request_key, "fingerprint": fingerprint},
            raw_response={"is_mock": is_mock, "model": model_name},
            structured_output=capa_proposal
        )
        db.add(run)

        await record_audit_event(
            db,
            case_id=case_id,
            event_type="AI_RUN_EXECUTED",
            delta={"run_id": run.id, "stage": "CAPA", "model": model_name, "is_mock": is_mock},
            note="Executed LangGraph AI CAPA generation"
        )

        await db.commit()
        await db.refresh(run)

        resp_out = AiRunResponse.model_validate(run)
        resp_out.actions_generated = created_actions_data if created_actions_data else capa_proposal.get("actions", [])
        return resp_out

    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported stage: {req.stage}"
        )


@router.get("/ai-runs", response_model=List[AiRunResponse])
async def list_ai_runs(case_id: str, db: AsyncSession = Depends(get_db)):
    return (await db.execute(select(AiRun).where(AiRun.case_id == case_id).order_by(AiRun.created_at.desc()))).scalars().all()


@router.get("/ai-runs/{run_id}", response_model=AiRunResponse)
async def get_ai_run(
    case_id: str,
    run_id: str,
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(AiRun).where(
            AiRun.id == run_id,
            AiRun.case_id == case_id
        )
    )
    run = res.scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="AI run not found")
    return run

