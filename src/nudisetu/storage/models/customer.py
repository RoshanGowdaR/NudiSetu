"""Customer and Consent models representing individuals and privacy consent records."""

import datetime
from typing import TYPE_CHECKING, List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nudisetu.storage.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from nudisetu.storage.models.handover import CallbackRequest, HumanHandover
    from nudisetu.storage.models.lead import Lead
    from nudisetu.storage.models.loan_application import LoanApplication
    from nudisetu.storage.models.session import VoiceSession


class Customer(Base, TimestampMixin):
    """Primary entity representing an individual customer/applicant."""

    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint(
            "preferred_language IN ('kannada', 'english', 'kanglish')",
            name="ck_customer_language",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'blocked')",
            name="ck_customer_status",
        ),
        Index("idx_customers_phone_hash", "phone_hash", unique=True),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    phone_masked: Mapped[str] = mapped_column(String(20), nullable=False)
    applicant_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    preferred_language: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="kannada",
        server_default="kannada",
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="active",
        server_default="active",
    )

    # Relationships
    leads: Mapped[List["Lead"]] = relationship(
        "Lead",
        back_populates="customer",
        cascade="all, delete-orphan",
    )
    loan_applications: Mapped[List["LoanApplication"]] = relationship(
        "LoanApplication",
        back_populates="customer",
        cascade="all, delete-orphan",
    )
    consents: Mapped[List["CustomerConsent"]] = relationship(
        "CustomerConsent",
        back_populates="customer",
        cascade="all, delete-orphan",
    )
    voice_sessions: Mapped[List["VoiceSession"]] = relationship(
        "VoiceSession",
        back_populates="customer",
    )
    callback_requests: Mapped[List["CallbackRequest"]] = relationship(
        "CallbackRequest",
        back_populates="customer",
        cascade="all, delete-orphan",
    )
    human_handovers: Mapped[List["HumanHandover"]] = relationship(
        "HumanHandover",
        back_populates="customer",
        cascade="all, delete-orphan",
    )


class CustomerConsent(Base):
    """Audit record capturing explicit, categorized customer privacy and consent states."""

    __tablename__ = "customer_consents"
    __table_args__ = (
        CheckConstraint(
            "consent_type IN ('call_interaction', 'voice_recording', 'transcript_retention', 'third_party_handover', 'data_processing')",
            name="ck_consent_type",
        ),
        CheckConstraint(
            "captured_channel IN ('voice_prompt', 'browser_simulator', 'sms_opt_in', 'written_consent')",
            name="ck_consent_captured_channel",
        ),
        Index("idx_consents_customer_id", "customer_id"),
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
    session_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("voice_sessions.id", ondelete="SET NULL"),
        nullable=True,
    )
    consent_type: Mapped[str] = mapped_column(String(50), nullable=False)
    is_granted: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    captured_channel: Mapped[str] = mapped_column(String(30), nullable=False)
    consent_timestamp: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )
    revoked_at: Mapped[Optional[datetime.datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    customer: Mapped["Customer"] = relationship("Customer", back_populates="consents")
