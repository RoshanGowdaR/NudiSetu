"""Pydantic schemas for Screening and Qualification Decision records."""

import datetime
from decimal import Decimal
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import LoanTypeEnum, ScreeningStatusEnum


class QualificationDecisionCreate(BaseModel):
    """Schema for recording a preliminary deterministic screening assessment."""

    model_config = ConfigDict(from_attributes=True)

    application_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    loan_type: LoanTypeEnum
    declared_income: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    declared_existing_emis: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    requested_loan_amount: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    calculated_foir_percentage: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    available_emi_capacity: Optional[Decimal] = Field(default=None, decimal_places=2)
    indicative_ltv_percentage: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    business_vintage_years: Optional[Decimal] = Field(default=None, ge=0, decimal_places=1)
    average_daily_balance: Optional[Decimal] = Field(default=None, ge=0, decimal_places=2)
    screening_status: ScreeningStatusEnum
    policy_rules_applied: Dict[str, Any] = Field(default_factory=dict)


class QualificationDecisionResponse(BaseModel):
    """Schema for reviewing qualification decisions."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    loan_type: LoanTypeEnum
    declared_income: Optional[Decimal] = None
    declared_existing_emis: Decimal
    requested_loan_amount: Optional[Decimal] = None
    calculated_foir_percentage: Optional[Decimal] = None
    available_emi_capacity: Optional[Decimal] = None
    indicative_ltv_percentage: Optional[Decimal] = None
    business_vintage_years: Optional[Decimal] = None
    average_daily_balance: Optional[Decimal] = None
    screening_status: ScreeningStatusEnum
    policy_rules_applied: Dict[str, Any]
    evaluated_at: datetime.datetime
