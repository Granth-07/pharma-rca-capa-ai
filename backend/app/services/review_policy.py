"""Case-level write isolation and explicit reopening for the single-user prototype."""
from fastapi import Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.database import get_db
from backend.app.models import Case, Hypothesis, CapaAction


async def guard_case_write(request: Request, db: AsyncSession = Depends(get_db)):
    case_id = request.path_params.get('case_id')
    if not case_id or request.method not in {'POST', 'PATCH', 'DELETE', 'PUT'}:
        return
    case = (await db.execute(select(Case).where(Case.id == case_id).with_for_update())).scalar_one_or_none()
    if case is None:
        raise HTTPException(404, 'Case not found')
    revision = request.headers.get('If-Match')
    if revision is not None and revision.strip('"') != str(case.current_revision):
        raise HTTPException(409, 'Case changed. Reload the case and review before retrying.')
    if case.status == 'CLOSED':
        body = await request.json() if request.url.path.endswith('/transitions') else {}
        if body.get('transition') not in {'REOPEN_INTAKE', 'REOPEN_RCA'} or not (body.get('rationale') or '').strip():
            raise HTTPException(409, 'Closed cases are read-only. Reopen with a documented rationale before editing.')
    # Every successful mutation commits a new revision; rollback preserves it on failure.
    case.current_revision += 1


async def invalidate_review(db, case, reason):
    """Retain historical events while requiring a fresh review after intake changes."""
    hypotheses = (await db.execute(select(Hypothesis).where(Hypothesis.case_id == case.id))).scalars().all()
    for hypothesis in hypotheses:
        if hypothesis.status == 'CONFIRMED':
            hypothesis.needs_re_review = True
    actions = (await db.execute(select(CapaAction).where(CapaAction.case_id == case.id))).scalars().all()
    for action in actions:
        action.status = 'DRAFT'
        action.effectiveness_outcome = 'PENDING'
        action.completed_at = None
        action.verified_at = None
        action.effectiveness_reviewed_at = None
    if hypotheses or actions:
        from backend.app.services.audit import record_audit_event
        await record_audit_event(db, case_id=case.id, event_type='REVIEW_INVALIDATED',
                                 delta={'reason': reason}, note='Intake changed; prior RCA/CAPA must be reviewed again. Historical audit events retained.')
    case.status = 'DRAFT'
