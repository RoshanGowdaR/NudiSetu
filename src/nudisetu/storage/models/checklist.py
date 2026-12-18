"""Document checklist models representing required verification artifacts."""

import datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nudisetu.storage.models.base import Base

if TYPE_CHECKING:
    from nudisetu.storage.models.lead import Lead
    from nudisetu.storage.models.loan_application import LoanApplication


class DocumentChecklist(Base):
    """Document checklist entity capturing generated documentation requirements for an applicant."""

    __tablename__ = "document_checklists"
    __table_args__ = (
        CheckConstraint(
            "loan_type IN ('personal', 'business', 'home')",
            name="ck_checklists_loan_type",
        ),
        CheckConstraint(
            "dispatch_channel IN ('whatsapp', 'sms', 'none')",
            name="ck_checklists_dispatch_channel",
        ),
        CheckConstraint(
            "dispatch_status IN ('pending', 'sent', 'failed')",
            name="ck_checklists_dispatch_status",
        ),
        Index("idx_checklists_application_id", "application_id"),
        Index("idx_checklists_lead_id", "lead_id"),
        Index("idx_checklists_generated_at", "generated_at"),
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
    loan_type: Mapped[str] = mapped_column(String(30), nullable=False)
    mandatory_documents: Mapped[List[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default="[]",
    )
    optional_documents: Mapped[List[Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
        server_default="[]",
    )
    dispatch_channel: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="none",
        server_default="none",
    )
    dispatch_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    dispatch_reference_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    generated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        nullable=False,
    )

    # Relationships
    application: Mapped["LoanApplication"] = relationship(
        "LoanApplication",
        back_populates="document_checklists",
    )
    lead: Mapped[Optional["Lead"]] = relationship(
        "Lead",
        back_populates="document_checklists",
    )
    items: Mapped[List["DocumentChecklistItem"]] = relationship(
        "DocumentChecklistItem",
        back_populates="checklist",
        cascade="all, delete-orphan",
    )


class DocumentChecklistItem(Base):
    """Itemized document requirement record with granular verification status."""

    __tablename__ = "document_checklist_items"
    __table_args__ = (
        CheckConstraint(
            "submission_status IN ('pending', 'submitted', 'exempted', 'rejected')",
            name="ck_checklist_item_submission_status",
        ),
        CheckConstraint(
            "verification_status IN ('unverified', 'verified_valid', 'verified_invalid', 'requires_reupload')",
            name="ck_checklist_item_verification_status",
        ),
        Index("idx_checklist_items_checklist_id", "checklist_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    checklist_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("document_checklists.id", ondelete="CASCADE"),
        nullable=False,
    )
    document_code: Mapped[str] = mapped_column(String(50), nullable=False)
    document_name: Mapped[str] = mapped_column(String(150), nullable=False)
    is_mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    submission_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default="pending",
    )
    verification_status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="unverified",
        server_default="unverified",
    )
    last_updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.clock_timestamp(),
        onupdate=func.clock_timestamp(),
        nullable=False,
    )

    # Relationships
    checklist: Mapped["DocumentChecklist"] = relationship(
        "DocumentChecklist",
        back_populates="items",
    )
