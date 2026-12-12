import asyncio
import socket
import logging
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy import create_engine, text
from backend.app.core.config import settings

from urllib.parse import urlparse

logger = logging.getLogger(__name__)

Base = declarative_base()


def get_db_host_port():
    try:
        url = urlparse(settings.DATABASE_URL)
        return url.hostname or "127.0.0.1", url.port or 5432
    except Exception:
        return "127.0.0.1", 5432


def is_postgres_accessible() -> bool:
    host, port = get_db_host_port()
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return True
    except Exception:
        return False


# Configure engine arguments
connect_args = {}
if "sqlite" in settings.DATABASE_URL:
    connect_args["check_same_thread"] = False

async_engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False,
    future=True,
    connect_args=connect_args,
    pool_pre_ping=True
)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)

sync_engine = create_engine(
    settings.SYNC_DATABASE_URL,
    echo=False,
    future=True,
    pool_pre_ping=True
)

SyncSessionLocal = sessionmaker(
    bind=sync_engine,
    autocommit=False,
    autoflush=False
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_db_health() -> bool:
    if settings.TESTING:
        return True
    if not is_postgres_accessible():
        return False
    try:
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.warning(f"Database health check failed: {e}")
        return False
