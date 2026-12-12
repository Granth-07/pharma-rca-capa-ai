from fastapi import APIRouter
from backend.app.core.database import check_db_health
from backend.app.core.config import settings
from backend.app.schemas import HealthResponse

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def get_health():
    db_ok = await check_db_health()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        database=db_ok,
        version="0.1.0",
        model=settings.GROQ_MODEL if settings.GROQ_API_KEY else "deterministic-mock-v1"
    )

