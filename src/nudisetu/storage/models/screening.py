"""Screening records capturing deterministic qualification decisions."""

import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Dict, Optional
import uuid
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nudisetu.storage.models.base import Base

if TYPE_CHECKING:
    from nudisetu.storage.models.lead import Lead
    from nudisetu.storage.models.loan_application import LoanApplication
    from nudisetu.storage.models.session import VoiceSession


class QualificationDecision(Base):
    """Immutable audit record of preliminary deterministic screening decisions."""

    __tablename__ = "qualification_decisions"
    __table_args__ = (
        CheckConstraint(
            "loan_type IN ('personal', 'business', 'home')",
            name="ck_decisions_loan_type",
        ),
        CheckConstraint(
            "declared_income IS NULL OR declared_income >= 0",
            name="ck_decisions_income_non_negative",
        ),
        CheckConstraint(
            "declared_existing_emis >= 0",
            name="ck_decisions_emis_non_negative",
        ),
        CheckConstraint(
            "requested_loan_amount IS NULL OR requested_loan_amount >= 0",
            name="ck_decisions_requested_amount_non_negative",
        ),
        CheckConstraint(
            "calculated_foir_percentage IS NULL OR calculated_foir_percentage >= 0",
            name="ck_decisions_foir_non_negative",
        ),
        CheckConstraint(
            "indicative_ltv_percentage IS NULL OR indicative_ltv_percentage >= 0",
            name="ck_decisions_ltv_non_negative",
        ),
        CheckConstraint(
            "business_vintage_years IS NULL OR business_vintage_years >= 0",
            name="ck_decisions_vintage_non_negative",
        ),
        CheckConstraint(
            "average_daily_balance IS NULL OR average_daily_balance >= 0",
            name="ck_decisions_adb_non_negative",
        ),
        CheckConstraint(
            "screening_status IN ('qualified_for_initial_screening', 'not_qualified_for_initial_screening', 'needs_more_information', 'manual_review', 'unsupported_product_or_lender')",
            name="ck_decisions_screening_status",
        ),
        Index("idx_decisions_application_id", "application_id"),
        Index("idx_decisions_lead_id", "lead_id"),
        Index("idx_decisions_session_id", "session_id"),
        Index("idx_decisions_screening_status", "screening_status"),
        Index("idx_decisions_evaluated_at", "evaluated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("loan_applications.id", ondelete="CASCADE"),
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
    loan_type: Mapped[str] = mapped_column(String(30), nullable=False)
    declared_income: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )
    declared_existing_emis: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0.00",
    )
    requested_loan_amount: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )
    calculated_foir_percentage: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
    )
    available_emi_capacity: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )
    indicative_ltv_percentage: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(5, 2),
        nullable=True,
    )
    business_vintage_years: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(4, 1),
        nullable=True,
    )
    average_daily_balance: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(12, 2),
        nullable=True,
    )
    screening_status: Mapped[str] = mapped_column(String(50), nullable=False)
    policy_rules_applied: Mapped[Dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
    )
    evaluated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )

    # Relationships
    application: Mapped["LoanApplication"] = relationship(
        "LoanApplication",
        back_populates="qualification_decisions",
    )
    lead: Mapped[Optional["Lead"]] = relationship(
        "Lead",
        back_populates="qualification_decisions",
    )
    session: Mapped[Optional["VoiceSession"]] = relationship(
        "VoiceSession",
        back_populates="decisions",
    )
