"""Pydantic schemas for Loan Applications and Product Detail specifications."""

import datetime
from decimal import Decimal
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import ApplicationStatusEnum, LoanTypeEnum


class PersonalDetailSchema(BaseModel):
    """Product-specific attributes for Salaried Personal Loan applications."""

    model_config = ConfigDict(from_attributes=True)

    employment_type: str = Field(..., description="salaried_private, salaried_govt, salaried_mnc, or other")
    monthly_net_income: Decimal = Field(..., ge=0, decimal_places=2)
    existing_monthly_emis: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    employer_name: Optional[str] = Field(default=None, max_length=150)
    salary_payment_mode: str = Field(default="bank_transfer")
    employment_vintage_months: Optional[int] = Field(default=None, ge=0)


class BusinessDetailSchema(BaseModel):
    """Product-specific attributes for MSME Business Loan applications."""

    model_config = ConfigDict(from_attributes=True)

    business_name: Optional[str] = Field(default=None, max_length=150)
    business_type: str = Field(..., description="retail_trader, wholesale_trader, etc.")
    registration_type: str = Field(..., description="gst, udyam, shop_establishment, trade_licence, unregistered")
    registration_vintage_months: int = Field(default=0, ge=0)
    monthly_turnover: Decimal = Field(..., ge=0, decimal_places=2)
    average_daily_balance: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    has_fssai_licence: bool = Field(default=False)


class HomeDetailSchema(BaseModel):
    """Product-specific attributes for Residential Home Loan applications."""

    model_config = ConfigDict(from_attributes=True)

    property_type: str = Field(..., description="ready_apartment, independent_house, etc.")
    property_purpose: str = Field(..., description="self_occupancy, investment, construction")
    estimated_property_value: Decimal = Field(..., gt=0, decimal_places=2)
    applicant_income_type: str = Field(..., description="salaried or self_employed")
    monthly_income: Decimal = Field(..., ge=0, decimal_places=2)
    existing_monthly_emis: Decimal = Field(default=Decimal("0.00"), ge=0, decimal_places=2)
    khata_type: str = Field(default="e_khata", description="e_khata, a_khata, etc.")


class LoanApplicationCreate(BaseModel):
    """Schema for initializing a new loan application."""

    model_config = ConfigDict(from_attributes=True)

    customer_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    loan_type: LoanTypeEnum
    requested_amount: Decimal = Field(..., gt=0, decimal_places=2)
    tenure_months: Optional[int] = Field(default=None, gt=0)
    application_status: ApplicationStatusEnum = Field(default=ApplicationStatusEnum.DRAFT)

    # Optional product details attached at creation
    personal_details: Optional[PersonalDetailSchema] = None
    business_details: Optional[BusinessDetailSchema] = None
    home_details: Optional[HomeDetailSchema] = None


class LoanApplicationResponse(BaseModel):
    """Schema for reading loan application data."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    loan_type: LoanTypeEnum
    requested_amount: Decimal
    tenure_months: Optional[int] = None
    application_status: ApplicationStatusEnum
    created_at: datetime.datetime
    updated_at: datetime.datetime

    personal_details: Optional[PersonalDetailSchema] = None
    business_details: Optional[BusinessDetailSchema] = None
    home_details: Optional[HomeDetailSchema] = None
