"""Database persistence service for audio session lifecycle metadata.

Enforces data minimization: zero raw audio storage, zero microphone recordings,
zero transcripts. Logs only structured transport lifecycle events.
"""

import datetime
import logging
from typing import Optional
import uuid

from sqlalchemy import select, update
from sqlalchemy.exc import SQLAlchemyError

from nudisetu.storage.database import get_sessionmaker
from nudisetu.storage.models.session import SessionEvent, VoiceSession

logger = logging.getLogger("nudisetu.audio.service")


def _ensure_uuid(session_id: str) -> uuid.UUID:
    """Parse or deterministically generate a UUID from session_id string."""
    try:
        return uuid.UUID(session_id)
    except (ValueError, AttributeError):
        return uuid.uuid5(uuid.NAMESPACE_DNS, session_id)


async def record_audio_session_start(
    session_id: str,
    channel: str = "browser_simulator",
    protocol_version: str = "1.0.0",
) -> None:
    """Record initial voice session metadata and session start event in PostgreSQL.
    
    Fault-tolerant: database issues log warnings without aborting live WebSocket audio.
    """
    session_uuid = _ensure_uuid(session_id)

    try:
        session_factory = get_sessionmaker()
        async with session_factory() as db_session:
            async with db_session.begin():
                # Check if session already exists
                stmt = select(VoiceSession).where(VoiceSession.session_token == session_id)
                res = await db_session.execute(stmt)
                existing = res.scalar_one_or_none()

                if not existing:
                    voice_session = VoiceSession(
                        id=session_uuid,
                        session_token=session_id,
                        channel=channel,
                        initial_language="kannada",
                        recording_consent_granted=False,
                        transcript_retention_consent=False,
                        terminal_state="active",
                        total_turns=0,
                        total_duration_seconds=0,
                        started_at=datetime.datetime.now(datetime.timezone.utc),
                    )
                    db_session.add(voice_session)
                    await db_session.flush()

                    # Record structured session start event
                    start_event = SessionEvent(
                        session_id=session_uuid,
                        turn_index=0,
                        event_type="AUDIO_SESSION_STARTED",
                        structured_payload={
                            "protocol_version": protocol_version,
                            "sample_rate": 16000,
                            "channels": 1,
                            "encoding": "pcm_s16le",
                            "frame_duration_ms": 20,
                        },
                        pii_redaction_verified=True,
                    )
                    db_session.add(start_event)

        logger.info("Recorded audio session start in DB for session %s", session_id)
    except Exception as e:
        logger.warning(
            "Failed to record audio session start in DB for session %s: %s",
            session_id,
            str(e),
        )


async def record_audio_session_stop(
    session_id: str,
    total_frames: int,
    total_duration_seconds: int,
    terminal_state: str = "completed",
    speech_segments_count: int = 0,
    total_speech_duration_ms: int = 0,
) -> None:
    """Record audio session completion, duration, and terminal state in PostgreSQL.
    
    Fault-tolerant: database issues log warnings without aborting WebSocket shutdown.
    """
    session_uuid = _ensure_uuid(session_id)

    try:
        session_factory = get_sessionmaker()
        async with session_factory() as db_session:
            async with db_session.begin():
                # Update voice session terminal state and duration
                stmt = (
                    update(VoiceSession)
                    .where(VoiceSession.id == session_uuid)
                    .values(
                        terminal_state=terminal_state,
                        total_duration_seconds=total_duration_seconds,
                        ended_at=datetime.datetime.now(datetime.timezone.utc),
                    )
                )
                await db_session.execute(stmt)

                # Append completion session event
                stop_event = SessionEvent(
                    session_id=session_uuid,
                    turn_index=1,
                    event_type="AUDIO_SESSION_STOPPED",
                    structured_payload={
                        "total_frames_received": total_frames,
                        "total_duration_seconds": total_duration_seconds,
                        "terminal_state": terminal_state,
                        "speech_segments_count": speech_segments_count,
                        "total_speech_duration_ms": total_speech_duration_ms,
                    },
                    pii_redaction_verified=True,
                )
                db_session.add(stop_event)

        logger.info(
            "Recorded audio session stop in DB for session %s (terminal_state=%s)",
            session_id,
            terminal_state,
        )
    except Exception as e:
        logger.warning(
            "Failed to record audio session stop in DB for session %s: %s",
            session_id,
            str(e),
        )
