"""Lead model representing a prospective borrower and their inquiry lifecycle."""

from typing import TYPE_CHECKING, List, Optional
import uuid
from sqlalchemy import (
    CheckConstraint,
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
    from nudisetu.storage.models.checklist import DocumentChecklist
    from nudisetu.storage.models.customer import Customer
    from nudisetu.storage.models.handover import CallbackRequest, HumanHandover
    from nudisetu.storage.models.loan_application import LoanApplication
    from nudisetu.storage.models.screening import QualificationDecision
    from nudisetu.storage.models.session import VoiceSession


class Lead(Base, TimestampMixin):
    """Prospective borrower lead record matching the architectural baseline specification."""

    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            "loan_type IN ('personal', 'business', 'home', 'unspecified')",
            name="ck_leads_loan_type",
        ),
        CheckConstraint(
            "lead_source IN ('inbound_voice', 'browser_simulator', 'partner_referral', 'direct_web')",
            name="ck_leads_source",
        ),
        CheckConstraint(
            "lead_status IN ('new', 'in_progress', 'qualified', 'disqualified', 'handed_over', 'converted', 'closed')",
            name="ck_leads_status",
        ),
        CheckConstraint(
            "current_screening_status IN ('qualified_for_initial_screening', 'not_qualified_for_initial_screening', 'needs_more_information', 'manual_review', 'unsupported_product_or_lender')",
            name="ck_leads_screening_status",
        ),
        Index("idx_leads_customer_id", "customer_id"),
        Index("idx_leads_phone_hash", "phone_hash"),
        Index("idx_leads_screening_status", "current_screening_status"),
        Index("idx_leads_created_at", "created_at"),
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
    phone_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    phone_masked: Mapped[str] = mapped_column(String(20), nullable=False)
    applicant_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    loan_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="unspecified",
        server_default="unspecified",
    )
    lead_source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="inbound_voice",
        server_default="inbound_voice",
    )
    lead_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="new",
        server_default="new",
    )
    current_screening_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="needs_more_information",
        server_default="needs_more_information",
    )
    assigned_officer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Relationships
    customer: Mapped["Customer"] = relationship("Customer", back_populates="leads")
    loan_applications: Mapped[List["LoanApplication"]] = relationship(
        "LoanApplication",
        back_populates="lead",
        cascade="all, delete-orphan",
    )
    voice_sessions: Mapped[List["VoiceSession"]] = relationship(
        "VoiceSession",
        back_populates="lead",
    )
    qualification_decisions: Mapped[List["QualificationDecision"]] = relationship(
        "QualificationDecision",
        back_populates="lead",
        cascade="all, delete-orphan",
    )
    document_checklists: Mapped[List["DocumentChecklist"]] = relationship(
        "DocumentChecklist",
        back_populates="lead",
        cascade="all, delete-orphan",
    )
    callback_requests: Mapped[List["CallbackRequest"]] = relationship(
        "CallbackRequest",
        back_populates="lead",
        cascade="all, delete-orphan",
    )
    human_handovers: Mapped[List["HumanHandover"]] = relationship(
        "HumanHandover",
        back_populates="lead",
        cascade="all, delete-orphan",
    )
