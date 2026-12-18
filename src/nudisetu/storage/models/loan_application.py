"""Loan Application and Product-Specific Detail models."""

from decimal import Decimal
from typing import TYPE_CHECKING, List, Optional
import uuid
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from nudisetu.storage.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from nudisetu.storage.models.checklist import DocumentChecklist
    from nudisetu.storage.models.customer import Customer
    from nudisetu.storage.models.lead import Lead
    from nudisetu.storage.models.screening import QualificationDecision


class LoanApplication(Base, TimestampMixin):
    """Core shared loan application entity linking customers, leads, and product details."""

    __tablename__ = "loan_applications"
    __table_args__ = (
        CheckConstraint(
            "loan_type IN ('personal', 'business', 'home')",
            name="ck_loan_applications_loan_type",
        ),
        CheckConstraint(
            "requested_amount > 0",
            name="ck_loan_applications_requested_amount_positive",
        ),
        CheckConstraint(
            "tenure_months IS NULL OR tenure_months > 0",
            name="ck_loan_applications_tenure_months_positive",
        ),
        CheckConstraint(
            "application_status IN ('draft', 'screening_in_progress', 'screened', 'documents_pending', 'ready_for_review', 'handed_over', 'closed')",
            name="ck_loan_applications_status",
        ),
        Index("idx_loan_applications_customer_id", "customer_id"),
        Index("idx_loan_applications_lead_id", "lead_id"),
        Index("idx_loan_applications_status", "application_status"),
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
    loan_type: Mapped[str] = mapped_column(String(30), nullable=False)
    requested_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
    )
    tenure_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    application_status: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="draft",
        server_default="draft",
    )

    # Relationships
    customer: Mapped["Customer"] = relationship("Customer", back_populates="loan_applications")
    lead: Mapped[Optional["Lead"]] = relationship("Lead", back_populates="loan_applications")

    personal_details: Mapped[Optional["PersonalLoanDetail"]] = relationship(
        "PersonalLoanDetail",
        back_populates="application",
        uselist=False,
        cascade="all, delete-orphan",
    )
    business_details: Mapped[Optional["BusinessLoanDetail"]] = relationship(
        "BusinessLoanDetail",
        back_populates="application",
        uselist=False,
        cascade="all, delete-orphan",
    )
    home_details: Mapped[Optional["HomeLoanDetail"]] = relationship(
        "HomeLoanDetail",
        back_populates="application",
        uselist=False,
        cascade="all, delete-orphan",
    )

    qualification_decisions: Mapped[List["QualificationDecision"]] = relationship(
        "QualificationDecision",
        back_populates="application",
        cascade="all, delete-orphan",
    )
    document_checklists: Mapped[List["DocumentChecklist"]] = relationship(
        "DocumentChecklist",
        back_populates="application",
        cascade="all, delete-orphan",
    )


class PersonalLoanDetail(Base):
    """Product-specific detail table for Salaried Personal Loan applications."""

    __tablename__ = "personal_loan_details"
    __table_args__ = (
        CheckConstraint(
            "employment_type IN ('salaried_private', 'salaried_govt', 'salaried_mnc', 'other')",
            name="ck_personal_employment_type",
        ),
        CheckConstraint(
            "monthly_net_income >= 0",
            name="ck_personal_monthly_net_income_non_negative",
        ),
        CheckConstraint(
            "existing_monthly_emis >= 0",
            name="ck_personal_existing_monthly_emis_non_negative",
        ),
        CheckConstraint(
            "salary_payment_mode IN ('bank_transfer', 'cheque', 'cash')",
            name="ck_personal_salary_payment_mode",
        ),
        CheckConstraint(
            "employment_vintage_months IS NULL OR employment_vintage_months >= 0",
            name="ck_personal_vintage_months_non_negative",
        ),
    )

    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("loan_applications.id", ondelete="CASCADE"),
        primary_key=True,
    )
    employment_type: Mapped[str] = mapped_column(String(50), nullable=False)
    monthly_net_income: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    existing_monthly_emis: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0.00",
    )
    employer_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    salary_payment_mode: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="bank_transfer",
        server_default="bank_transfer",
    )
    employment_vintage_months: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    # Relationships
    application: Mapped["LoanApplication"] = relationship(
        "LoanApplication",
        back_populates="personal_details",
    )


class BusinessLoanDetail(Base):
    """Product-specific detail table for Self-Employed / MSME Business Loan applications."""

    __tablename__ = "business_loan_details"
    __table_args__ = (
        CheckConstraint(
            "business_type IN ('retail_trader', 'wholesale_trader', 'manufacturer', 'service_provider', 'food_and_beverage', 'other')",
            name="ck_business_type",
        ),
        CheckConstraint(
            "registration_type IN ('gst', 'udyam', 'shop_establishment', 'trade_licence', 'unregistered')",
            name="ck_business_registration_type",
        ),
        CheckConstraint(
            "registration_vintage_months >= 0",
            name="ck_business_vintage_months_non_negative",
        ),
        CheckConstraint(
            "monthly_turnover >= 0",
            name="ck_business_turnover_non_negative",
        ),
        CheckConstraint(
            "average_daily_balance >= 0",
            name="ck_business_adb_non_negative",
        ),
    )

    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("loan_applications.id", ondelete="CASCADE"),
        primary_key=True,
    )
    business_name: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    business_type: Mapped[str] = mapped_column(String(50), nullable=False)
    registration_type: Mapped[str] = mapped_column(String(50), nullable=False)
    registration_vintage_months: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default="0",
    )
    monthly_turnover: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    average_daily_balance: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0.00",
    )
    has_fssai_licence: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )

    # Relationships
    application: Mapped["LoanApplication"] = relationship(
        "LoanApplication",
        back_populates="business_details",
    )


class HomeLoanDetail(Base):
    """Product-specific detail table for Residential Home Loan and Mortgage applications."""

    __tablename__ = "home_loan_details"
    __table_args__ = (
        CheckConstraint(
            "property_type IN ('ready_apartment', 'under_construction_flat', 'independent_house', 'plot_and_construction', 'resale_property')",
            name="ck_home_property_type",
        ),
        CheckConstraint(
            "property_purpose IN ('self_occupancy', 'investment', 'construction')",
            name="ck_home_property_purpose",
        ),
        CheckConstraint(
            "estimated_property_value > 0",
            name="ck_home_property_value_positive",
        ),
        CheckConstraint(
            "applicant_income_type IN ('salaried', 'self_employed')",
            name="ck_home_income_type",
        ),
        CheckConstraint(
            "monthly_income >= 0",
            name="ck_home_monthly_income_non_negative",
        ),
        CheckConstraint(
            "existing_monthly_emis >= 0",
            name="ck_home_existing_monthly_emis_non_negative",
        ),
        CheckConstraint(
            "khata_type IN ('e_khata', 'a_khata', 'b_khata', 'village_panchayat', 'unknown')",
            name="ck_home_khata_type",
        ),
    )

    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("loan_applications.id", ondelete="CASCADE"),
        primary_key=True,
    )
    property_type: Mapped[str] = mapped_column(String(50), nullable=False)
    property_purpose: Mapped[str] = mapped_column(String(30), nullable=False)
    estimated_property_value: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    applicant_income_type: Mapped[str] = mapped_column(String(30), nullable=False)
    monthly_income: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    existing_monthly_emis: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        default=Decimal("0.00"),
        server_default="0.00",
    )
    khata_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="e_khata",
        server_default="e_khata",
    )

    # Relationships
    application: Mapped["LoanApplication"] = relationship(
        "LoanApplication",
        back_populates="home_details",
    )
