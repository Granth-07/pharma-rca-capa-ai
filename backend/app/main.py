import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.core.database import is_postgres_accessible
from backend.app.routes import health, cases, evidence, rca, capa, ai_runs

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pharma_rca")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing Pharma RCA API application...")
    if not settings.TESTING and is_postgres_accessible():
        logger.info("Database is reachable. Apply schema changes with Alembic before using the API.")
    yield
    logger.info("Shutting down Pharma RCA API application...")


app = FastAPI(
    title="Pharma RCA & CAPA Module API",
    description="Single-user prototype for Deviation Intake, Root Cause Analysis, and CAPA Tracking; not a validated regulatory system.",
    version="0.1.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Top-level health route
app.include_router(health.router)

# API v1 routes
api_v1_prefix = "/api/v1"
app.include_router(health.router, prefix=api_v1_prefix)
app.include_router(cases.router, prefix=api_v1_prefix)
app.include_router(evidence.router, prefix=api_v1_prefix)
app.include_router(rca.router, prefix=api_v1_prefix)
app.include_router(capa.router, prefix=api_v1_prefix)
app.include_router(ai_runs.router, prefix=api_v1_prefix)
