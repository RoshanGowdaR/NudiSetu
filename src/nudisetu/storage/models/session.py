"""Voice session metadata and minimal structured session event models."""

import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nudisetu.storage.models.base import Base

if TYPE_CHECKING:
    from nudisetu.storage.models.customer import Customer
    from nudisetu.storage.models.handover import CallbackRequest, HumanHandover
    from nudisetu.storage.models.lead import Lead
    from nudisetu.storage.models.screening import QualificationDecision


class VoiceSession(Base):
    """Voice qualification session metadata tracking duration, channel, and consent state.

    Enforces data minimization: zero raw audio storage, zero verbatim transcripts by default.
    """

    __tablename__ = "voice_sessions"
    __table_args__ = (
        CheckConstraint(
            "channel IN ('browser_simulator', 'telephony_sip', 'pstn')",
            name="ck_sessions_channel",
        ),
        CheckConstraint(
            "initial_language IN ('kannada', 'english', 'kanglish')",
            name="ck_sessions_language",
        ),
        Index("idx_voice_sessions_customer_id", "customer_id"),
        Index("idx_voice_sessions_lead_id", "lead_id"),
        Index("idx_voice_sessions_started_at", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
    )
    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("leads.id", ondelete="SET NULL"),
        nullable=True,
    )
    session_token: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    channel: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="browser_simulator",
        server_default="browser_simulator",
    )
    initial_language: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="kannada",
        server_default="kannada",
    )
    recording_consent_granted: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    transcript_retention_consent: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    terminal_state: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="initialized",
        server_default="initialized",
    )
    total_turns: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    total_duration_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    human_handover_requested: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    started_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )
    ended_at: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    customer: Mapped[Optional["Customer"]] = relationship(
        "Customer",
        back_populates="voice_sessions",
    )
    lead: Mapped[Optional["Lead"]] = relationship(
        "Lead",
        back_populates="voice_sessions",
    )
    events: Mapped[List["SessionEvent"]] = relationship(
        "SessionEvent",
        back_populates="session",
        cascade="all, delete-orphan",
    )
    decisions: Mapped[List["QualificationDecision"]] = relationship(
        "QualificationDecision",
        back_populates="session",
    )
    callback_requests: Mapped[List["CallbackRequest"]] = relationship(
        "CallbackRequest",
        back_populates="session",
    )
    human_handovers: Mapped[List["HumanHandover"]] = relationship(
        "HumanHandover",
        back_populates="session",
    )


class SessionEvent(Base):
    """Structured, minimal conversational event log capturing parameter confirmations and state shifts."""

    __tablename__ = "session_events"
    __table_args__ = (
        UniqueConstraint("session_id", "turn_index", name="uq_session_events_session_turn"),
        Index("idx_session_events_session_id", "session_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("voice_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    turn_index: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)
    structured_payload: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    pii_redaction_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )

    # Relationships
    session: Mapped["VoiceSession"] = relationship("VoiceSession", back_populates="events")
