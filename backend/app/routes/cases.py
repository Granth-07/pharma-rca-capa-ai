import uuid
from datetime import datetime, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.core.config import settings
from backend.app.models import (
    Case, CaseIntake, EvidenceAssessment, Hypothesis, CapaAction, AuditEvent, Passage
)
from backend.app.schemas import (
    CaseCreate, CaseResponse, CaseListItemResponse,
    CaseIntakeUpdate, CaseIntakeResponse, ApplyPatchRequest,
    TransitionRequest, TransitionResponse,
    AuditEventResponse
)
from backend.app.services.audit import record_audit_event
from backend.app.services.review_policy import invalidate_review

from backend.app.services.review_policy import guard_case_write

router = APIRouter(dependencies=[Depends(guard_case_write)], prefix="/cases", tags=["Cases"])


@router.post("", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
async def create_case(case_in: CaseCreate, db: AsyncSession = Depends(get_db)):
    # Auto-generate reference if not provided
    ref = case_in.reference
    if not ref:
        count_res = await db.execute(select(Case))
        count = len(count_res.scalars().all()) + 1
        ref = f"DEV-2026-{count:03d}"

    case = Case(
        id=str(uuid.uuid4()),
        reference=ref,
        title=case_in.title,
        severity=case_in.severity,
        status="DRAFT",
        current_revision=1
    )
    db.add(case)

    # Initialize empty intake draft
    intake = CaseIntake(
        id=str(uuid.uuid4()),
        case_id=case.id,
        deviation_ref=ref,
        title=case_in.title,
        batch_numbers=[],
        missing_information=[],
        conflicting_values=[],
        field_citations={},
        reviewer_overrides={}
    )
    db.add(intake)

    await record_audit_event(
        db,
        case_id=case.id,
        event_type="CASE_CREATED",
        delta={"reference": ref, "title": case_in.title, "status": "DRAFT"},
        note="Initial investigation case draft initialized"
    )

    await db.commit()

    # Re-fetch with relationships
    return await get_case(case.id, db)


@router.get("", response_model=List[CaseListItemResponse])
async def list_cases(
    status_filter: Optional[str] = Query(None, alias="status"),
    search: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db)
):
    query = select(Case).order_by(desc(Case.created_at))
    if status_filter:
        query = query.where(Case.status == status_filter)
    if search:
        query = query.where(
            (Case.reference.ilike(f"%{search}%")) | (Case.title.ilike(f"%{search}%"))
        )

    res = await db.execute(query)
    cases = res.scalars().all()
    return cases


@router.get("/{case_id}", response_model=CaseResponse)
async def get_case(case_id: str, db: AsyncSession = Depends(get_db)):
    query = (
        select(Case)
        .where(Case.id == case_id)
        .options(
            selectinload(Case.intake),
            selectinload(Case.evidence).selectinload(EvidenceAssessment.passage),
            selectinload(Case.hypotheses).selectinload(Hypothesis.evidence_links),
            selectinload(Case.capa_actions),
            selectinload(Case.audit_events)
        )
    )
    res = await db.execute(query)
    case = res.scalar_one_or_none()
    if not case:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Case with ID {case_id} not found"
        )
    return case


@router.patch("/{case_id}/intake", response_model=CaseIntakeResponse)
async def update_case_intake(
    case_id: str,
    update_data: CaseIntakeUpdate,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    intake_res = await db.execute(select(CaseIntake).where(CaseIntake.case_id == case_id))
    intake = intake_res.scalar_one_or_none()
    if not intake:
        intake = CaseIntake(id=str(uuid.uuid4()), case_id=case_id)
        db.add(intake)

    delta = {}
    current_overrides = dict(intake.reviewer_overrides or {})
    update_dict = update_data.model_dump(exclude_unset=True)
    for field, val in update_dict.items():
        if field == "reviewer_overrides" and val is not None:
            current_overrides.update(val)
        else:
            old_val = getattr(intake, field, None)
            if old_val != val:
                setattr(intake, field, val)
                delta[field] = {"old": old_val, "new": val}
                current_overrides[field] = f"Reviewer manual edit ({datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')})"

    if delta and case.status != "DRAFT":
        await invalidate_review(db, case, "Manual intake edit")
        intake.confirmed_by = None
        intake.confirmed_at = None
    intake.reviewer_overrides = current_overrides

    # Update case title and reference if changed in intake
    if "title" in update_dict and update_dict["title"]:
        case.title = update_dict["title"]
    if "deviation_ref" in update_dict and update_dict["deviation_ref"]:
        case.reference = update_dict["deviation_ref"]



    await record_audit_event(
        db,
        case_id=case_id,
        event_type="INTAKE_EDITED",
        delta=delta,
        note="Reviewer manually edited intake fields"
    )

    await db.commit()
    await db.refresh(intake)
    return intake


@router.post("/{case_id}/apply-patch", response_model=CaseIntakeResponse)
async def apply_intake_patch(
    case_id: str,
    req: ApplyPatchRequest,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    intake_res = await db.execute(select(CaseIntake).where(CaseIntake.case_id == case_id))
    intake = intake_res.scalar_one_or_none()
    if not intake:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Intake record not found")

    overrides = dict(intake.reviewer_overrides or {})
    delta = {}
    for key, val in req.patch_fields.items():
        if hasattr(intake, key):
            old_val = getattr(intake, key)
            setattr(intake, key, val)
            overrides[key] = f"Reviewer patch ({req.explanation or 'AI assistant'})"
            delta[key] = {"old": old_val, "new": val}
            if key == "title" and val:
                case.title = val
            elif key == "deviation_ref" and val:
                case.reference = val

    if delta and case.status != "DRAFT":
        await invalidate_review(db, case, "Reviewer intake patch")
        intake.confirmed_by = None
        intake.confirmed_at = None
    intake.reviewer_overrides = overrides


    await record_audit_event(
        db,
        case_id=case_id,
        event_type="INTAKE_PATCH_APPLIED",
        delta=delta,
        note=req.explanation or "Applied natural language correction patch"
    )

    await db.commit()
    await db.refresh(intake)
    return intake


@router.get("/{case_id}/events", response_model=List[AuditEventResponse])
async def get_case_events(case_id: str, db: AsyncSession = Depends(get_db)):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    if not case_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    res = await db.execute(
        select(AuditEvent)
        .where(AuditEvent.case_id == case_id)
        .order_by(desc(AuditEvent.created_at))
    )
    return res.scalars().all()


@router.post("/{case_id}/transitions", response_model=TransitionResponse)
async def transition_case_workflow(
    case_id: str,
    req: TransitionRequest,
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(Case)
        .where(Case.id == case_id)
        .options(
            selectinload(Case.intake),
            selectinload(Case.evidence),
            selectinload(Case.hypotheses),
            selectinload(Case.capa_actions)
        )
    )
    res = await db.execute(query)
    case = res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    prev_status = case.status
    transition = req.transition

    if transition in {"SUBMIT_RCA_REVIEW", "APPROVE_CAPA", "CLOSE_CASE"}:
        if any(h.needs_re_review for h in case.hypotheses):
            raise HTTPException(status_code=422, detail="RCA evidence or conclusions changed; resolve hypothesis re-review before proceeding.")

    if transition == "CONFIRM_INTAKE":
        if case.status != "DRAFT":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Cannot confirm intake from status {case.status}. Expected DRAFT."
            )
        if not case.intake or not case.intake.problem_statement:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Intake requires a problem statement before confirmation."
            )
        case.status = "IN_INVESTIGATION"
        case.intake.confirmed_by = settings.AUDIT_ACTOR
        case.intake.confirmed_at = datetime.now(timezone.utc)

    elif transition == "SUBMIT_RCA_REVIEW":
        if case.status != "IN_INVESTIGATION":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Cannot review RCA from status {case.status}. Expected IN_INVESTIGATION."
            )
        # Check that there is a confirmed primary cause or inconclusive rationale
        has_primary = any(h.is_primary_cause and h.status == "CONFIRMED" for h in case.hypotheses)
        if not has_primary and not req.rationale:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="RCA review requires either a confirmed primary cause or documented inconclusive rationale."
            )
        case.status = "RCA_REVIEWED"

    elif transition == "APPROVE_CAPA":
        if case.status != "RCA_REVIEWED":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Cannot approve CAPA from status {case.status}. Expected RCA_REVIEWED."
            )
        if not case.capa_actions and not req.rationale:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="CAPA approval requires drafted actions or explicit 'No CAPA required' rationale."
            )
        for action in case.capa_actions:
            if not (action.owner_name or "").strip() or not (action.due_date or "").strip():
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"CAPA approval requires an explicit assigned owner and due date for action '{action.title}'."
                )
            if action.status == "DRAFT":
                action.status = "APPROVED"
        case.status = "CAPA_APPROVED"

    elif transition == "CLOSE_CASE":
        if case.status != "CAPA_APPROVED":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Cannot close case from status {case.status}. Expected CAPA_APPROVED."
            )
        if not case.capa_actions:
            if not req.rationale:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Closing a case with no CAPA actions requires an explicitly documented rationale."
                )
        else:
            for action in case.capa_actions:
                if action.status != "VERIFIED":
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Cannot close case: CAPA '{action.title}' is still in status {action.status} (requires VERIFIED)."
                    )
                if action.effectiveness_outcome == "FAIL":
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Cannot close case: CAPA '{action.title}' effectiveness review outcome is FAIL. Failed effectiveness requires follow-up CAPA and blocks case closure."
                    )
                if action.effectiveness_outcome != "PASS":
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail=f"Cannot close case: CAPA '{action.title}' effectiveness review outcome is {action.effectiveness_outcome} (requires PASS)."
                    )
        case.status = "CLOSED"

    elif transition == "REOPEN_INTAKE":
        await invalidate_review(db, case, "Explicit intake reopening")
        if case.intake:
            case.intake.confirmed_by = None
            case.intake.confirmed_at = None

    elif transition == "REOPEN_RCA":
        case.status = "IN_INVESTIGATION"

    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported transition: {transition}"
        )

    await record_audit_event(
        db,
        case_id=case_id,
        event_type=f"WORKFLOW_{transition}",
        delta={"previous_status": prev_status, "new_status": case.status, "transition": transition},
        note=req.rationale
    )

    await db.commit()

    return TransitionResponse(
        case_id=case_id,
        previous_status=prev_status,
        current_status=case.status,
        transition=transition,
        message=f"Case transitioned to {case.status}"
    )

