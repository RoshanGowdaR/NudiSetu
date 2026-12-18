"""Pydantic v2 schemas for deterministic loan policy inputs, checklists, and evaluations."""

import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

from nudisetu.schemas.enums import LoanTypeEnum, ScreeningStatusEnum


class DocumentRequirement(BaseModel):
    """Specification of an individual required document."""

    model_config = ConfigDict(from_attributes=True)

    document_code: str = Field(..., description="Machine-readable unique document identifier")
    document_name: str = Field(..., description="Human-readable document description")
    is_mandatory: bool = Field(default=True, description="Whether the document is strictly required")
    category: str = Field(..., description="Document category (identity, income, property, business)")


class PolicyChecklistResult(BaseModel):
    """Categorized document checklist derived deterministically from policy evaluation."""

    model_config = ConfigDict(from_attributes=True)

    mandatory_documents: List[DocumentRequirement] = Field(default_factory=list)
    optional_documents: List[DocumentRequirement] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Policy Input Schemas
# ---------------------------------------------------------------------------

class PersonalLoanPolicyInput(BaseModel):
    """Input parameters for personal loan deterministic policy evaluation."""

    model_config = ConfigDict(from_attributes=True)

    net_monthly_salary: Optional[Decimal] = Field(
        default=None,
        description="Declared net monthly take-home salary after taxes and deductions",
    )
    existing_monthly_emis: Decimal = Field(
        default=Decimal("0.00"),
        description="Declared total monthly EMI obligations across all active loans",
    )
    proposed_monthly_emi: Optional[Decimal] = Field(
        default=None,
        description="Estimated or proposed monthly EMI for the requested loan",
    )
    requested_amount: Optional[Decimal] = Field(
        default=None,
        description="Total requested loan principal amount",
    )
    tenure_months: Optional[int] = Field(
        default=None,
        description="Requested tenure in months",
    )

    @field_validator("net_monthly_salary", "existing_monthly_emis", "proposed_monthly_emi", "requested_amount")
    @classmethod
    def reject_negative_amounts(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and v < Decimal("0.00"):
            raise ValueError("Monetary values cannot be negative")
        return v

    @field_validator("tenure_months")
    @classmethod
    def reject_non_positive_tenure(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v <= 0:
            raise ValueError("Tenure months must be strictly greater than zero")
        return v


class BusinessLoanPolicyInput(BaseModel):
    """Input parameters for MSME business loan deterministic policy evaluation."""

    model_config = ConfigDict(from_attributes=True)

    monthly_sales: Optional[Decimal] = Field(
        default=None,
        description="Average monthly sales turnover in INR",
    )
    average_daily_balance: Optional[Decimal] = Field(
        default=None,
        description="Continuous average daily bank balance (ADB) in primary account",
    )
    registration_date: Optional[datetime.date] = Field(
        default=None,
        description="Official business registration date (GST, Udyam, Trade Licence)",
    )
    registration_vintage_months: Optional[int] = Field(
        default=None,
        description="Alternative registration vintage in months if exact date is unknown",
    )
    business_type: str = Field(
        default="retail_trader",
        description="Business activity classification (e.g. retail_trader, food_and_beverage, hotel_restaurant)",
    )
    requested_amount: Optional[Decimal] = Field(
        default=None,
        description="Requested business loan amount",
    )
    evaluation_date: Optional[datetime.date] = Field(
        default=None,
        description="Reference evaluation date (defaults to current date in calculation)",
    )

    @field_validator("monthly_sales", "average_daily_balance", "requested_amount")
    @classmethod
    def reject_negative_amounts(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and v < Decimal("0.00"):
            raise ValueError("Monetary values cannot be negative")
        return v

    @field_validator("registration_vintage_months")
    @classmethod
    def reject_negative_vintage(cls, v: Optional[int]) -> Optional[int]:
        if v is not None and v < 0:
            raise ValueError("Registration vintage months cannot be negative")
        return v


class HomeLoanPolicyInput(BaseModel):
    """Input parameters for residential home loan deterministic policy evaluation."""

    model_config = ConfigDict(from_attributes=True)

    property_value: Optional[Decimal] = Field(
        default=None,
        description="Estimated or documented property acquisition / construction value",
    )
    requested_amount: Optional[Decimal] = Field(
        default=None,
        description="Requested home loan principal amount",
    )
    applicant_income_type: str = Field(
        default="salaried",
        description="Income source classification: 'salaried' or 'self_employed'",
    )
    monthly_income: Optional[Decimal] = Field(
        default=None,
        description="Net monthly income (salary for salaried, net business income for self-employed)",
    )
    existing_monthly_emis: Decimal = Field(
        default=Decimal("0.00"),
        description="Existing monthly EMI obligations",
    )
    has_building_plan: bool = Field(
        default=False,
        description="Whether a municipal/sanctioned building-approved plan is available",
    )

    @field_validator("property_value", "requested_amount", "monthly_income", "existing_monthly_emis")
    @classmethod
    def reject_negative_amounts(cls, v: Optional[Decimal]) -> Optional[Decimal]:
        if v is not None and v < Decimal("0.00"):
            raise ValueError("Monetary values cannot be negative")
        return v


# ---------------------------------------------------------------------------
# Policy Evaluation Result Schema
# ---------------------------------------------------------------------------

class PolicyEvaluationResult(BaseModel):
    """Comprehensive, deterministic evaluation output capturing rules, calculations, and guidance."""

    model_config = ConfigDict(from_attributes=True)

    policy_name: str
    policy_version: str
    loan_type: str
    screening_status: ScreeningStatusEnum
    
    # Financial metrics calculated deterministically
    calculated_foir_percentage: Optional[Decimal] = None
    available_emi_capacity: Optional[Decimal] = None
    indicative_ltv_percentage: Optional[Decimal] = None
    business_vintage_years: Optional[Decimal] = None
    average_daily_balance: Optional[Decimal] = None

    # Input snapshot (minimized, zero sensitive PII)
    declared_income: Optional[Decimal] = None
    declared_existing_emis: Decimal = Decimal("0.00")
    requested_loan_amount: Optional[Decimal] = None

    # Indicative customer guidance (purely informational)
    indicative_loan_envelope_min: Optional[Decimal] = None
    indicative_loan_envelope_max: Optional[Decimal] = None
    indicative_tenure_months_min: Optional[int] = None
    indicative_tenure_months_max: Optional[int] = None
    indicative_interest_rate_guidance: Optional[Decimal] = None

    # Generated checklist
    checklist: PolicyChecklistResult = Field(default_factory=PolicyChecklistResult)

    # Operational trace
    rule_outcomes: Dict[str, Any] = Field(default_factory=dict)
    review_flags: List[str] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    rejection_reasons: List[str] = Field(default_factory=list)
    disclaimer: str

    evaluated_at: datetime.datetime
