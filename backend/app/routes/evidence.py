import uuid
import hashlib
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel

from backend.app.core.database import get_db
from backend.app.core.config import settings
from backend.app.models import Case, CaseSource, Passage, EvidenceAssessment, Hypothesis, HypothesisEvidenceLink
from backend.app.schemas import (
    EvidenceAssessmentResponse, EvidenceQualifyRequest, CaseSourceResponse
)
from backend.app.services.audit import record_audit_event
from backend.app.services.ingestion import ingest_file, IngestionError

from backend.app.services.review_policy import guard_case_write

router = APIRouter(dependencies=[Depends(guard_case_write)], prefix="/cases/{case_id}", tags=["Evidence"])


class PasteSourcePayload(BaseModel):
    filename: str = "pasted_note.txt"
    content: str


@router.post("/sources", response_model=CaseSourceResponse, status_code=status.HTTP_201_CREATED)
async def add_source(
    case_id: str,
    file: Optional[UploadFile] = File(None),
    filename: Optional[str] = Form(None),
    paste_content: Optional[str] = Form(None),
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    case = case_res.scalar_one_or_none()
    if not case:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    if file:
        content_bytes = await file.read()
        target_fn = file.filename or "uploaded_file.txt"
    elif paste_content:
        content_bytes = paste_content.encode("utf-8")
        target_fn = filename or "pasted_note.txt"
    else:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Either an upload file or pasted content must be provided."
        )

    try:
        source_type, metadata, parsed_passages = ingest_file(target_fn, content_bytes)
    except IngestionError as ie:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=ie.message)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Ingestion failed: {str(e)}")

    file_hash = hashlib.sha256(content_bytes).hexdigest()

    case_source = CaseSource(
        id=str(uuid.uuid4()),
        case_id=case_id,
        source_type=source_type,
        filename=target_fn,
        file_hash=file_hash,
        raw_content=content_bytes.decode("utf-8", errors="replace"),
        parsed_metadata=metadata
    )
    db.add(case_source)

    created_passages = []
    for p_data in parsed_passages:
        passage = Passage(
            id=str(uuid.uuid4()),
            case_source_id=case_source.id,
            case_id=case_id,
            passage_index=p_data["passage_index"],
            page_number=p_data["page_number"],
            start_line=p_data["start_line"],
            end_line=p_data["end_line"],
            text_content=p_data["text_content"],
            locator_hash=p_data["locator_hash"]
        )
        db.add(passage)
        created_passages.append(passage)

        # Create corresponding pending EvidenceAssessment
        ev = EvidenceAssessment(
            id=str(uuid.uuid4()),
            case_id=case_id,
            passage_id=passage.id,
            relevance="DIRECT",
            qualification_status="PENDING",
            reliability_rationale=f"Original {source_type} document passage."
        )
        db.add(ev)



    await record_audit_event(
        db,
        case_id=case_id,
        event_type="SOURCE_INGESTED",
        delta={
            "source_id": case_source.id,
            "filename": target_fn,
            "source_type": source_type,
            "passages_count": len(created_passages)
        },
        note=f"Ingested {source_type} source '{target_fn}' with {len(created_passages)} passages."
    )

    await db.commit()

    # Re-fetch with passages
    res = await db.execute(
        select(CaseSource)
        .where(CaseSource.id == case_source.id)
        .options(selectinload(CaseSource.passages))
    )
    return res.scalar_one()


@router.get("/sources", response_model=List[CaseSourceResponse])
async def list_sources(case_id: str, db: AsyncSession = Depends(get_db)):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    if not case_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    res = await db.execute(
        select(CaseSource)
        .where(CaseSource.case_id == case_id)
        .options(selectinload(CaseSource.passages))
        .order_by(CaseSource.created_at)
    )
    return res.scalars().all()


@router.get("/evidence", response_model=List[EvidenceAssessmentResponse])
async def list_evidence(case_id: str, db: AsyncSession = Depends(get_db)):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    if not case_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    res = await db.execute(
        select(EvidenceAssessment)
        .where(EvidenceAssessment.case_id == case_id)
        .options(
            selectinload(EvidenceAssessment.passage).selectinload(Passage.source)
        )
        .order_by(EvidenceAssessment.updated_at.desc())
    )
    return res.scalars().all()


@router.patch("/evidence/{evidence_id}", response_model=EvidenceAssessmentResponse)
async def qualify_evidence(
    case_id: str,
    evidence_id: str,
    req: EvidenceQualifyRequest,
    db: AsyncSession = Depends(get_db)
):
    case_res = await db.execute(select(Case).where(Case.id == case_id))
    if not case_res.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Case not found")

    res = await db.execute(
        select(EvidenceAssessment)
        .where(
            EvidenceAssessment.id == evidence_id,
            EvidenceAssessment.case_id == case_id
        )
        .options(
            selectinload(EvidenceAssessment.passage).selectinload(Passage.source)
        )
    )
    evidence = res.scalar_one_or_none()
    if not evidence:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence assessment not found")

    if req.qualification_status == "EXCLUDED" and not (req.exclusion_reason or "").strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Exclusion requires a documented reason."
        )

    prev_status = evidence.qualification_status
    evidence.qualification_status = req.qualification_status
    evidence.exclusion_reason = req.exclusion_reason
    if req.reliability_rationale is not None:
        evidence.reliability_rationale = req.reliability_rationale
    if req.reviewer_notes is not None:
        evidence.reviewer_notes = req.reviewer_notes
    evidence.updated_by = settings.AUDIT_ACTOR

    # If qualification changed, find any CONFIRMED hypotheses linked to this passage and flag for re-review
    if prev_status != req.qualification_status:
        links_res = await db.execute(
            select(HypothesisEvidenceLink)
            .join(Hypothesis, Hypothesis.id == HypothesisEvidenceLink.hypothesis_id)
            .where(
                Hypothesis.case_id == case_id,
                HypothesisEvidenceLink.passage_id == evidence.passage_id,
                Hypothesis.status == "CONFIRMED"
            )
        )
        affected_links = links_res.scalars().all()
        flagged_ids = []
        for link in affected_links:
            hypo_res = await db.execute(select(Hypothesis).where(Hypothesis.id == link.hypothesis_id))
            hypo = hypo_res.scalar_one_or_none()
            if hypo:
                hypo.needs_re_review = True
                flagged_ids.append(hypo.id)

        if flagged_ids:
            await record_audit_event(
                db,
                case_id=case_id,
                event_type="EVIDENCE_REOPENED_FLAGGED",
                delta={
                    "evidence_id": evidence_id,
                    "passage_id": evidence.passage_id,
                    "previous_status": prev_status,
                    "new_status": req.qualification_status,
                    "flagged_hypotheses": flagged_ids
                },
                note=f"Evidence qualification changed to {req.qualification_status}. Flagged {len(flagged_ids)} confirmed hypothesis(es) for re-review."
            )

    await record_audit_event(
        db,
        case_id=case_id,
        event_type="EVIDENCE_QUALIFIED",
        delta={
            "evidence_id": evidence_id,
            "previous_status": prev_status,
            "new_status": req.qualification_status,
            "exclusion_reason": req.exclusion_reason
        },
        note=f"Reviewer updated evidence qualification to {req.qualification_status}"
    )

    await db.commit()
    await db.refresh(evidence)
    return evidence

