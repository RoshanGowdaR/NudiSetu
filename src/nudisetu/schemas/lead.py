"""Pydantic schemas for Lead records."""

import datetime
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import LeadSourceEnum, LeadStatusEnum, LoanTypeEnum, ScreeningStatusEnum


class LeadCreate(BaseModel):
    """Schema for initializing a new loan applicant lead."""

    model_config = ConfigDict(from_attributes=True)

    customer_id: uuid.UUID
    phone_hash: str = Field(..., min_length=64, max_length=64)
    phone_masked: str = Field(..., min_length=5, max_length=20)
    applicant_name: Optional[str] = Field(default=None, max_length=100)
    loan_type: LoanTypeEnum = Field(default=LoanTypeEnum.UNSPECIFIED)
    lead_source: LeadSourceEnum = Field(default=LeadSourceEnum.INBOUND_VOICE)
    lead_status: LeadStatusEnum = Field(default=LeadStatusEnum.NEW)
    current_screening_status: ScreeningStatusEnum = Field(default=ScreeningStatusEnum.NEEDS_MORE_INFO)
    assigned_officer_id: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = None


class LeadResponse(BaseModel):
    """Safe schema for reading lead details."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    phone_masked: str
    applicant_name: Optional[str] = None
    loan_type: LoanTypeEnum
    lead_source: LeadSourceEnum
    lead_status: LeadStatusEnum
    current_screening_status: ScreeningStatusEnum
    assigned_officer_id: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime.datetime
    updated_at: datetime.datetime
