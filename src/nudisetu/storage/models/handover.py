"""Callback request and live human handover models."""

import datetime
from typing import TYPE_CHECKING, Optional
import uuid
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nudisetu.storage.models.base import Base

if TYPE_CHECKING:
    from nudisetu.storage.models.customer import Customer
    from nudisetu.storage.models.lead import Lead
    from nudisetu.storage.models.session import VoiceSession


class CallbackRequest(Base):
    """Customer-requested callback appointment entity."""

    __tablename__ = "callback_requests"
    __table_args__ = (
        CheckConstraint(
            "customer_preferred_language IN ('kannada', 'english', 'kanglish')",
            name="ck_callbacks_language",
        ),
        CheckConstraint(
            "status IN ('pending', 'in_progress', 'resolved', 'cancelled')",
            name="ck_callbacks_status",
        ),
        Index("idx_callbacks_customer_id", "customer_id"),
        Index("idx_callbacks_lead_id", "lead_id"),
        Index("idx_callbacks_status", "status"),
        Index("idx_callbacks_requested_time", "requested_callback_time"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("leads.id", ondelete="SET NULL"),
        nullable=True,
    )
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("voice_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    requested_callback_time: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    contact_number_masked: Mapped[str] = mapped_column(String(20), nullable=False)
    customer_preferred_language: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="kannada",
        server_default="kannada",
    )
    handover_reason: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    assigned_officer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )
    resolved_at: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    customer: Mapped["Customer"] = relationship("Customer", back_populates="callback_requests")
    lead: Mapped[Optional["Lead"]] = relationship("Lead", back_populates="callback_requests")
    session: Mapped[Optional["VoiceSession"]] = relationship("VoiceSession", back_populates="callback_requests")


class HumanHandover(Base):
    """Live call transfer and loan officer handover tracking record."""

    __tablename__ = "human_handovers"
    __table_args__ = (
        CheckConstraint(
            "status IN ('requested', 'queued', 'accepted', 'rejected', 'completed', 'cancelled')",
            name="ck_handovers_status",
        ),
        Index("idx_handovers_customer_id", "customer_id"),
        Index("idx_handovers_lead_id", "lead_id"),
        Index("idx_handovers_status", "status"),
        Index("idx_handovers_transferred_at", "transferred_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    customer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
    )
    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("leads.id", ondelete="SET NULL"),
        nullable=True,
    )
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("voice_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    reason: Mapped[str] = mapped_column(String(150), nullable=False)
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="requested",
        server_default="requested",
    )
    assigned_officer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    sip_transfer_endpoint: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    transferred_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )
    completed_at: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    customer: Mapped["Customer"] = relationship("Customer", back_populates="human_handovers")
    lead: Mapped[Optional["Lead"]] = relationship("Lead", back_populates="human_handovers")
    session: Mapped[Optional["VoiceSession"]] = relationship("VoiceSession", back_populates="human_handovers")
