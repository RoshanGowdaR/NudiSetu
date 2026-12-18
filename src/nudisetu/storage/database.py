"""Asynchronous database engine and session management for NudiSetu."""

import logging
from typing import AsyncGenerator, Optional
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from nudisetu.config import Settings, get_settings
from nudisetu.storage.models import Base

logger = logging.getLogger(__name__)

_engine: Optional[AsyncEngine] = None
_sessionmaker: Optional[async_sessionmaker[AsyncSession]] = None


def get_engine(settings: Optional[Settings] = None) -> AsyncEngine:
    """Get or initialize the singleton AsyncEngine."""
    global _engine
    if _engine is None:
        cfg = settings or get_settings()
        db_url = cfg.get_database_url(async_driver=True)
        _engine = create_async_engine(
            db_url,
            pool_size=cfg.db_pool_size,
            max_overflow=cfg.db_max_overflow,
            pool_timeout=cfg.db_pool_timeout,
            echo=False,
            future=True,
        )
        logger.info(
            "Initialized async database engine (host=%s, port=%d, db=%s, pool_size=%d)",
            cfg.postgres_host,
            cfg.postgres_port,
            cfg.postgres_db,
            cfg.db_pool_size,
        )
    return _engine


def get_sessionmaker(engine: Optional[AsyncEngine] = None) -> async_sessionmaker[AsyncSession]:
    """Get or initialize the async sessionmaker factory."""
    global _sessionmaker
    if _sessionmaker is None:
        eng = engine or get_engine()
        _sessionmaker = async_sessionmaker(
            bind=eng,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _sessionmaker


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency for yielding an asynchronous database session."""
    session_factory = get_sessionmaker()
    async with session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def check_database_health(engine: Optional[AsyncEngine] = None) -> bool:
    """Execute a lightweight SELECT 1 query to verify database connectivity.
    
    Returns True if reachable, False on genuine connection failures or timeouts.
    Never exposes database credentials or sensitive details in error logs.
    Does not mask programming errors or event-loop lifecycle defects.
    """
    eng = engine or get_engine()
    try:
        async with eng.connect() as conn:
            result = await conn.execute(text("SELECT 1"))
            scalar = result.scalar()
            return scalar == 1
    except (SQLAlchemyError, OSError) as exc:
        logger.warning(
            "Database health check failed (connection unreachable): %s",
            type(exc).__name__,
        )
        return False
    except Exception as exc:
        logger.error(
            "Database health check encountered unexpected system/lifecycle error (%s)",
            type(exc).__name__,
            exc_info=True,
        )
        raise


async def close_engine() -> None:
    """Gracefully dispose the async database engine connection pool."""
    global _engine, _sessionmaker
    try:
        if _engine is not None:
            logger.info("Disposing async database engine connection pool...")
            await _engine.dispose()
    finally:
        _engine = None
        _sessionmaker = None
