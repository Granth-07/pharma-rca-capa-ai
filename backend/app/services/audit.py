import uuid
from typing import Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.models import AuditEvent
from backend.app.core.config import settings


async def record_audit_event(
    db: AsyncSession,
    case_id: str,
    event_type: str,
    delta: Dict[str, Any],
    note: Optional[str] = None,
    actor: Optional[str] = None
) -> AuditEvent:
    event = AuditEvent(
        id=str(uuid.uuid4()),
        case_id=case_id,
        event_type=event_type,
        actor=actor or settings.AUDIT_ACTOR,
        delta=delta or {},
        note=note
    )
    db.add(event)
    return event
