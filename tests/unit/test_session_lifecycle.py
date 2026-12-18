"""Unit tests for database session lifecycle and cleanup."""

from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from nudisetu.storage.database import close_engine, get_db_session


@pytest.mark.asyncio
async def test_session_lifecycle_success():
    """Verify session is cleanly closed on normal completion."""
    mock_session = AsyncMock()
    mock_sessionmaker = MagicMock()
    mock_session_ctx = AsyncMock()
    mock_session_ctx.__aenter__.return_value = mock_session
    mock_sessionmaker.return_value = mock_session_ctx

    with patch("nudisetu.storage.database.get_sessionmaker", return_value=mock_sessionmaker):
        session_gen = get_db_session()
        session = await anext(session_gen)
        assert session is mock_session
        # Complete generator
        try:
            await anext(session_gen)
        except StopAsyncIteration:
            pass
        mock_session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_session_lifecycle_rollback_on_exception():
    """Verify session rolls back and closes when an unhandled exception occurs."""
    mock_session = AsyncMock()
    mock_sessionmaker = MagicMock()
    mock_session_ctx = AsyncMock()
    mock_session_ctx.__aenter__.return_value = mock_session
    mock_sessionmaker.return_value = mock_session_ctx

    with patch("nudisetu.storage.database.get_sessionmaker", return_value=mock_sessionmaker):
        session_gen = get_db_session()
        session = await anext(session_gen)
        assert session is mock_session
        with pytest.raises(RuntimeError, match="Simulated application error"):
            await session_gen.athrow(RuntimeError("Simulated application error"))

        mock_session.rollback.assert_awaited_once()
        mock_session.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_close_engine_disposal():
    """Verify close_engine disposes active AsyncEngine."""
    with patch("nudisetu.storage.database._engine", new=AsyncMock()) as mock_eng:
        await close_engine()
        mock_eng.dispose.assert_awaited_once()
