import uuid
from typing import List, Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.core.database import get_db
from backend.app.models import Case, CapaAction, Hypothesis
from backend.app.schemas import CapaActionCreate, CapaActionUpdate, CapaActionResponse
from backend.app.services.audit import record_audit_event

from backend.app.services.review_policy import guard_case_write

router = APIRouter(dependencies=[Depends(guard_case_write)], prefix="/cases/{case_id}", tags=["CAPA"])


@router.get("/capa", response_model=List[CapaActionResponse])
async def list_capa_actions(case_id: str, db: AsyncSession = Depends(get_db)):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    if not case_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    res = await db.execute(
        select(CapaAction)
        .where(CapaAction.case_id == case_id)
        .order_by(CapaAction.created_at)
    )
    return res.scalars().all()


@router.post("/capa", response_model=CapaActionResponse, status_code=status.HTTP_201_CREATED)
async def create_capa_action(
    case_id: str,
    action_in: CapaActionCreate,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    # Cross-case guard: if hypothesis_id is supplied, verify it belongs to this case
    if action_in.hypothesis_id:
        hypo_res = await db.execute(
            select(Hypothesis).where(
                Hypothesis.id == action_in.hypothesis_id,
                Hypothesis.case_id == case_id
            )
        )
        if not hypo_res.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Cross-case hypothesis linking is strictly prohibited."
            )

    action = CapaAction(
        id=str(uuid.uuid4()),
        case_id=case_id,
        hypothesis_id=action_in.hypothesis_id,
        action_type=action_in.action_type,
        title=action_in.title,
        description=action_in.description,
        rationale=action_in.rationale,
        owner_role=action_in.owner_role,
        owner_name=action_in.owner_name,
        due_date=action_in.due_date,
        priority=action_in.priority,
        verification_metric=action_in.verification_metric,
        verification_target=action_in.verification_target,
        effectiveness_window_days=action_in.effectiveness_window_days,
        status="DRAFT",
        effectiveness_outcome="PENDING",
        implementation_evidence=action_in.implementation_evidence
    )
    db.add(action)


    await record_audit_event(
        db,
        case_id=case_id,
        event_type="CAPA_ACTION_CREATED",
        delta={"action_id": action.id, "title": action.title, "type": action.action_type},
        note=f"Created {action.action_type} action: {action.title}"
    )

    await db.commit()
    await db.refresh(action)
    return action


@router.patch("/capa/{action_id}", response_model=CapaActionResponse)
async def update_capa_action(
    case_id: str,
    action_id: str,
    action_update: CapaActionUpdate,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    res = await db.execute(
        select(CapaAction).where(
            CapaAction.id == action_id,
            CapaAction.case_id == case_id
        )
    )
    action = res.scalar_one_or_none()
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA action not found")

    update_dict = action_update.model_dump(exclude_unset=True)
    target_status = update_dict.get("status", action.status)
    target_outcome = update_dict.get("effectiveness_outcome", action.effectiveness_outcome)
    target_owner = update_dict.get("owner_name", action.owner_name)
    target_due = update_dict.get("due_date", action.due_date)
    target_evidence = update_dict.get("implementation_evidence", action.implementation_evidence)

    allowed_transitions = {
        "DRAFT": {"DRAFT", "APPROVED"},
        "APPROVED": {"APPROVED", "COMPLETED"},
        "COMPLETED": {"COMPLETED", "VERIFIED"},
        "VERIFIED": {"VERIFIED"},
    }
    if target_status not in allowed_transitions.get(action.status, set()):
        raise HTTPException(status_code=422, detail="CAPA actions must progress through approval, completion, then verification.")

    # Rule 1: Approval requires explicit owner and due date
    if target_status in {"APPROVED", "COMPLETED", "VERIFIED"}:
        if not (target_owner or "").strip() or not (target_due or "").strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Approving CAPA action '{action.title}' requires an explicit assigned owner and due date."
            )

    # Rule 2: Completion requires documented implementation evidence
    if target_status in {"COMPLETED", "VERIFIED"}:
        if not target_evidence or not target_evidence.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Marking CAPA action '{action.title}' completed requires documented implementation evidence."
            )
        if not action.completed_at:
            action.completed_at = datetime.now(timezone.utc)

    # Rule 3: Verification requires effectiveness review outcome (PASS or FAIL)
    if target_status == "VERIFIED":
        if target_outcome not in ["PASS", "FAIL"]:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Verifying CAPA action '{action.title}' requires an effectiveness outcome of PASS or FAIL (currently {target_outcome})."
            )
        if not action.verified_at:
            action.verified_at = datetime.now(timezone.utc)
        action.effectiveness_reviewed_at = datetime.now(timezone.utc)

    delta = {}

    for field, val in update_dict.items():
        old_val = getattr(action, field, None)
        if old_val != val:
            setattr(action, field, val)
            delta[field] = {"old": str(old_val), "new": str(val)}



    await record_audit_event(
        db,
        case_id=case_id,
        event_type="CAPA_ACTION_UPDATED",
        delta=delta,
        note=f"Updated CAPA action {action.title} (Status: {action.status}, Outcome: {action.effectiveness_outcome})"
    )

    await db.commit()
    await db.refresh(action)
    return action


@router.delete("/capa/{action_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_capa_action(
    case_id: str,
    action_id: str,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    if not case_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    res = await db.execute(
        select(CapaAction).where(
            CapaAction.id == action_id,
            CapaAction.case_id == case_id
        )
    )
    action = res.scalar_one_or_none()
    if not action:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="CAPA action not found")

    if action.status not in ["DRAFT"]:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Cannot delete CAPA action '{action.title}' in status {action.status}. Only DRAFT actions can be deleted."
        )

    await db.delete(action)
    await record_audit_event(
        db,
        case_id=case_id,
        event_type="CAPA_ACTION_DELETED",
        delta={"action_id": action_id, "title": action.title},
        note=f"Deleted draft CAPA action '{action.title}'"
    )

    await db.commit()
    return None

