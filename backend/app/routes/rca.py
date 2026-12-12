import uuid
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from backend.app.core.database import get_db
from backend.app.core.config import settings
from backend.app.models import Case, Hypothesis, HypothesisEvidenceLink, Passage, EvidenceAssessment
from backend.app.schemas import (
    HypothesisResponse,
    HypothesisCreateRequest,
    HypothesisUpdateRequest,
    HypothesisConfirmRequest,
    LinkEvidenceRequest,
    InconclusiveRcaRequest,
    RcaUpdateRequest
)
from backend.app.services.audit import record_audit_event

from backend.app.services.review_policy import guard_case_write

router = APIRouter(dependencies=[Depends(guard_case_write)], prefix="/cases/{case_id}", tags=["RCA"])


def validate_review_edit(hypo: Hypothesis, changes: Dict[str, Any]):
    """Only the evidence-checked confirmation endpoint can grant review authority."""
    if (changes.get("status") == "CONFIRMED"
            or changes.get("is_primary_cause") is True
            or changes.get("needs_re_review") is False):
        raise HTTPException(status_code=422, detail="Use the confirm endpoint to confirm a cause or clear re-review after checking evidence.")
    if changes.get("status") is not None and changes["status"] not in {"OPEN", "SUPPORTED", "RULED_OUT"}:
        raise HTTPException(status_code=422, detail="Invalid hypothesis status.")
    if hypo.status == "CONFIRMED" and any(
        key in changes and changes[key] != getattr(hypo, key)
        for key in ("statement", "category", "rationale", "status", "is_primary_cause")
    ):
        hypo.needs_re_review = True


async def load_hypothesis_with_links(db: AsyncSession, hypothesis_id: str, case_id: str) -> Optional[Hypothesis]:
    query = (
        select(Hypothesis)
        .where(Hypothesis.id == hypothesis_id, Hypothesis.case_id == case_id)
        .options(
            selectinload(Hypothesis.evidence_links)
            .selectinload(HypothesisEvidenceLink.passage)
            .selectinload(Passage.source),
            selectinload(Hypothesis.evidence_links)
            .selectinload(HypothesisEvidenceLink.passage)
            .selectinload(Passage.evidence_assessment)
        )
    )
    res = await db.execute(query)
    return res.scalar_one_or_none()


def serialize_hypothesis(hypo: Hypothesis) -> Dict[str, Any]:
    links_data = []
    for link in hypo.evidence_links:
        ev_status = "PENDING"
        if link.passage and link.passage.evidence_assessment:
            ev_status = link.passage.evidence_assessment.qualification_status

        passage_data = None
        if link.passage:
            passage_data = {
                "id": link.passage.id,
                "case_source_id": link.passage.case_source_id,
                "case_id": link.passage.case_id,
                "passage_index": link.passage.passage_index,
                "page_number": link.passage.page_number,
                "start_line": link.passage.start_line,
                "end_line": link.passage.end_line,
                "text_content": link.passage.text_content,
                "locator_hash": link.passage.locator_hash,
                "created_at": link.passage.created_at
            }

        links_data.append({
            "id": link.id,
            "hypothesis_id": link.hypothesis_id,
            "passage_id": link.passage_id,
            "link_type": link.link_type,
            "notes": link.notes,
            "created_at": link.created_at,
            "passage": passage_data,
            "qualification_status": ev_status
        })

    return {
        "id": hypo.id,
        "case_id": hypo.case_id,
        "method": hypo.method,
        "category": hypo.category,
        "statement": hypo.statement,
        "status": hypo.status,
        "is_primary_cause": hypo.is_primary_cause,
        "needs_re_review": hypo.needs_re_review,
        "rationale": hypo.rationale,
        "open_checks": hypo.open_checks or [],
        "order_index": hypo.order_index,
        "created_at": hypo.created_at,
        "updated_at": hypo.updated_at,
        "evidence_links": links_data
    }


@router.get("/hypotheses", response_model=List[HypothesisResponse])
async def list_hypotheses(case_id: str, db: AsyncSession = Depends(get_db)):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    if not case_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    query = (
        select(Hypothesis)
        .where(Hypothesis.case_id == case_id)
        .options(
            selectinload(Hypothesis.evidence_links)
            .selectinload(HypothesisEvidenceLink.passage)
            .selectinload(Passage.source),
            selectinload(Hypothesis.evidence_links)
            .selectinload(HypothesisEvidenceLink.passage)
            .selectinload(Passage.evidence_assessment)
        )
        .order_by(Hypothesis.order_index, Hypothesis.created_at)
    )
    res = await db.execute(query)
    hypotheses = res.scalars().all()
    return [serialize_hypothesis(h) for h in hypotheses]


@router.post("/hypotheses", response_model=HypothesisResponse, status_code=status.HTTP_201_CREATED)
async def create_hypothesis(
    case_id: str,
    req: HypothesisCreateRequest,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    hypo = Hypothesis(
        id=str(uuid.uuid4()),
        case_id=case_id,
        method=req.method,
        category=req.category,
        statement=req.statement,
        status="OPEN",
        is_primary_cause=False,
        needs_re_review=False,
        open_checks=req.open_checks or [],
        order_index=req.order_index or 0
    )
    db.add(hypo)


    await record_audit_event(
        db,
        case_id=case_id,
        event_type="HYPOTHESIS_CREATED",
        delta={
            "hypothesis_id": hypo.id,
            "method": hypo.method,
            "category": hypo.category,
            "statement": hypo.statement
        },
        note=f"Created {req.method} hypothesis under {req.category}"
    )

    await db.commit()
    loaded = await load_hypothesis_with_links(db, hypo.id, case_id)
    return serialize_hypothesis(loaded)


@router.patch("/hypotheses/{hypothesis_id}", response_model=HypothesisResponse)
async def update_hypothesis(
    case_id: str,
    hypothesis_id: str,
    req: HypothesisUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    hypo = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    if not hypo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hypothesis not found")

    validate_review_edit(hypo, req.model_dump(exclude_unset=True))
    if req.statement is not None:
        hypo.statement = req.statement
    if req.category is not None:
        hypo.category = req.category
    if req.status is not None:
        hypo.status = req.status
    if req.rationale is not None:
        hypo.rationale = req.rationale
    if req.is_primary_cause is not None:
        hypo.is_primary_cause = req.is_primary_cause
    if req.open_checks is not None:
        hypo.open_checks = req.open_checks
    if req.needs_re_review is not None:
        hypo.needs_re_review = req.needs_re_review

    await record_audit_event(
        db,
        case_id=case_id,
        event_type="HYPOTHESIS_UPDATED",
        delta={"hypothesis_id": hypothesis_id, "status": hypo.status, "statement": hypo.statement},
        note=f"Updated hypothesis {hypothesis_id}"
    )

    await db.commit()
    loaded = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    return serialize_hypothesis(loaded)


@router.post("/hypotheses/{hypothesis_id}/evidence", response_model=HypothesisResponse)
async def link_evidence(
    case_id: str,
    hypothesis_id: str,
    req: LinkEvidenceRequest,
    db: AsyncSession = Depends(get_db)
):
    hypo = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    if not hypo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hypothesis not found")

    # Validate passage exists and strictly belongs to this case (Cross-case citation guard)
    passage_res = await db.execute(select(Passage).where(Passage.id == req.passage_id))
    passage = passage_res.scalar_one_or_none()
    if not passage:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Passage not found")

    if passage.case_id != case_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cross-case citations and evidence links are strictly prohibited."
        )

    # Check for existing link
    existing_link = next((l for l in hypo.evidence_links if l.passage_id == req.passage_id), None)
    if existing_link:
        existing_link.link_type = req.link_type
        existing_link.notes = req.notes
    else:
        new_link = HypothesisEvidenceLink(
            id=str(uuid.uuid4()),
            hypothesis_id=hypothesis_id,
            passage_id=req.passage_id,
            link_type=req.link_type,
            notes=req.notes
        )
        db.add(new_link)

    # If linked evidence contradicts and hypothesis was confirmed, flag for re-review
    if hypo.status == "CONFIRMED":
        hypo.needs_re_review = True

    await record_audit_event(
        db,
        case_id=case_id,
        event_type="EVIDENCE_LINKED",
        delta={
            "hypothesis_id": hypothesis_id,
            "passage_id": req.passage_id,
            "link_type": req.link_type
        },
        note=f"Linked passage {req.passage_id} to hypothesis as {req.link_type}"
    )

    await db.commit()
    loaded = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    return serialize_hypothesis(loaded)


@router.delete("/hypotheses/{hypothesis_id}/evidence/{link_id}", response_model=HypothesisResponse)
async def unlink_evidence(
    case_id: str,
    hypothesis_id: str,
    link_id: str,
    db: AsyncSession = Depends(get_db)
):
    hypo = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    if not hypo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hypothesis not found")

    link_res = await db.execute(
        select(HypothesisEvidenceLink)
        .where(HypothesisEvidenceLink.id == link_id, HypothesisEvidenceLink.hypothesis_id == hypothesis_id)
    )
    link = link_res.scalar_one_or_none()
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence link not found")

    passage_id = link.passage_id
    await db.delete(link)

    # If this was a confirmed hypothesis, deleting supporting evidence requires re-review check
    if hypo.status == "CONFIRMED":
        hypo.needs_re_review = True

    await record_audit_event(
        db,
        case_id=case_id,
        event_type="EVIDENCE_UNLINKED",
        delta={"hypothesis_id": hypothesis_id, "link_id": link_id, "passage_id": passage_id},
        note=f"Unlinked passage {passage_id} from hypothesis {hypothesis_id}"
    )

    await db.commit()
    loaded = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    return serialize_hypothesis(loaded)


@router.post("/hypotheses/{hypothesis_id}/confirm", response_model=HypothesisResponse)
async def confirm_cause(
    case_id: str,
    hypothesis_id: str,
    req: HypothesisConfirmRequest,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    hypo = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    if not hypo:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hypothesis not found")

    # Enforce Rule 1: Documented reviewer rationale is required
    rationale = (req.rationale or "").strip()
    if not rationale:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Confirmation requires a documented reviewer rationale."
        )

    # Enforce Rule 2: Qualified supporting evidence is mandatory
    qualified_supporting_links = [
        link for link in hypo.evidence_links
        if link.link_type == "SUPPORTS"
        and link.passage
        and link.passage.evidence_assessment
        and link.passage.evidence_assessment.qualification_status == "QUALIFIED"
    ]
    if not qualified_supporting_links:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Confirmation requires at least one QUALIFIED supporting evidence record."
        )

    # Enforce Rule 3: Contradictions must be addressed
    contradicting_links = [
        link for link in hypo.evidence_links
        if link.link_type == "CONTRADICTS"
    ]
    if contradicting_links:
        has_disposition = bool((req.contradiction_disposition or "").strip())
        disposition_in_rationale = any(
            w in rationale.lower()
            for w in ["contradict", "discrepan", "reconcil", "refut", "address", "ruled out", "overrule"]
        )
        if not (has_disposition or disposition_in_rationale):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unresolved contradictory evidence must be explicitly addressed in the reviewer rationale."
            )

    # If confirming as primary cause, demote existing primary causes
    if req.is_primary_cause:
        await db.execute(
            update(Hypothesis)
            .where(Hypothesis.case_id == case_id)
            .values(is_primary_cause=False)
        )
        hypo.is_primary_cause = True
    else:
        hypo.is_primary_cause = False

    combined_rationale = rationale
    if req.contradiction_disposition:
        combined_rationale += f"\n\nContradiction Disposition: {req.contradiction_disposition.strip()}"

    hypo.status = "CONFIRMED"
    hypo.rationale = combined_rationale
    hypo.needs_re_review = False

    # Move case status to RCA_REVIEWED
    case.status = "RCA_REVIEWED"


    await record_audit_event(
        db,
        case_id=case_id,
        event_type="RCA_CAUSE_CONFIRMED",
        delta={
            "hypothesis_id": hypothesis_id,
            "statement": hypo.statement,
            "is_primary_cause": hypo.is_primary_cause,
            "rationale": combined_rationale,
            "supporting_evidence_ids": [l.passage_id for l in qualified_supporting_links]
        },
        note=f"Reviewer confirmed {'primary' if hypo.is_primary_cause else 'contributing'} cause: '{hypo.statement[:80]}...'"
    )

    await db.commit()
    loaded = await load_hypothesis_with_links(db, hypothesis_id, case_id)
    return serialize_hypothesis(loaded)


@router.post("/rca/inconclusive", response_model=Dict[str, Any])
async def mark_rca_inconclusive(
    case_id: str,
    req: InconclusiveRcaRequest,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    rationale = (req.rationale or "").strip()
    if not rationale:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Marking an investigation inconclusive requires a documented reviewer rationale."
        )

    # Investigation remains in progress (IN_INVESTIGATION)
    case.status = "IN_INVESTIGATION"


    await record_audit_event(
        db,
        case_id=case_id,
        event_type="RCA_MARKED_INCONCLUSIVE",
        delta={
            "rationale": rationale,
            "containment_verification_plan": req.containment_verification_plan
        },
        note="Reviewer documented investigation as inconclusive pending further containment verification."
    )

    await db.commit()
    return {
        "status": "INCONCLUSIVE",
        "case_id": case_id,
        "rationale": rationale,
        "containment_verification_plan": req.containment_verification_plan
    }


@router.patch("/rca", response_model=List[HypothesisResponse])
async def update_rca(
    case_id: str,
    req: RcaUpdateRequest,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    hypotheses_res = await db.execute(
        select(Hypothesis)
        .where(Hypothesis.case_id == case_id)
    )
    existing_hypotheses = {h.id: h for h in hypotheses_res.scalars().all()}

    if req.primary_cause_id:
        raise HTTPException(status_code=422, detail="Use the confirm endpoint to select a primary cause.")

    # Validate the entire batch before applying changes.
    for h_data in req.hypotheses:
        h_id = h_data.get("id")
        if h_id not in existing_hypotheses:
            raise HTTPException(status_code=422, detail="Hypothesis must belong to this case.")
        validate_review_edit(existing_hypotheses[h_id], h_data)

    for h_data in req.hypotheses:
        h_id = h_data.get("id")
        if h_id and h_id in existing_hypotheses:
            h = existing_hypotheses[h_id]
            if "status" in h_data:
                h.status = h_data["status"]
            if "statement" in h_data:
                h.statement = h_data["statement"]
            if "rationale" in h_data:
                h.rationale = h_data["rationale"]
            if "is_primary_cause" in h_data:
                h.is_primary_cause = h_data["is_primary_cause"]



    await record_audit_event(
        db,
        case_id=case_id,
        event_type="RCA_UPDATED",
        delta={
            "primary_cause_id": req.primary_cause_id,
            "conclusion": req.investigation_conclusion,
            "inconclusive_rationale": req.inconclusive_rationale
        },
        note="Reviewer updated RCA hypotheses and conclusions"
    )

    await db.commit()
    all_hypo = await list_hypotheses(case_id, db)
    return all_hypo

