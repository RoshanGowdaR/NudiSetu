"""Real PostgreSQL 16 integration tests.

These tests execute actual network socket connections against the local PostgreSQL 16 instance.
They share a module-scoped event loop to prevent cross-event-loop connection pool collisions,
and clean up the application's global engine when tests conclude.
"""

import pytest
import pytest_asyncio
from sqlalchemy import text

from nudisetu.config import get_settings
from nudisetu.storage.database import (
    check_database_health,
    close_engine,
    get_engine,
    get_sessionmaker,
)

pytestmark = [pytest.mark.integration]


@pytest_asyncio.fixture(scope="module", loop_scope="module", autouse=True)
async def postgres_integration_lifecycle():
    """Module-scoped database lifecycle fixture for PostgreSQL integration tests.

    Ensures that all integration tests in this module run on the same module-scoped event loop,
    reusing the application's global AsyncEngine safely without cross-loop connection pool errors.
    Disposes the engine and resets sessionmaker on teardown, even if tests fail.
    """
    await close_engine()
    try:
        yield
    finally:
        await close_engine()


@pytest.mark.asyncio(loop_scope="module")
async def test_real_postgres_connection_and_ping():
    """Verify live asynchronous connectivity to the real PostgreSQL 16 instance."""
    settings = get_settings()

    # Verify database health check passes
    is_ready = await check_database_health()
    if not is_ready:
        pytest.skip(
            f"PostgreSQL 16 instance at {settings.postgres_host}:{settings.postgres_port} "
            f"is unreachable. Start PostgreSQL via Docker Compose to run live integration tests."
        )

    # Use the application's actual database engine
    engine = get_engine()
    async with engine.connect() as conn:
        result = await conn.execute(text("SELECT version();"))
        version_str = result.scalar()
        assert version_str is not None
        assert "PostgreSQL" in version_str


@pytest.mark.asyncio(loop_scope="module")
async def test_real_postgres_session_query():
    """Verify real PostgreSQL transaction query and scalar execution using AsyncSession."""
    is_ready = await check_database_health()
    if not is_ready:
        pytest.skip("PostgreSQL 16 instance is unreachable. Skipping live session query test.")

    # 1. Get the application's session factory
    session_factory = get_sessionmaker()

    # 2. Create an actual AsyncSession
    async with session_factory() as session:
        # 3. Execute SELECT 1 + 1 AS sum
        result = await session.execute(text("SELECT 1 + 1 AS sum;"))
        # 4. Assert the scalar result equals 2
        scalar_result = result.scalar()
        assert scalar_result == 2

    # 5. & 6. Verify session closure and appropriate transaction/session cleanup
    assert not session.in_transaction()
    assert session.sync_session._transaction is None
