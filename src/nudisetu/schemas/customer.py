"""Pydantic schemas for Customer and Consent entities."""

import datetime
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import CapturedChannelEnum, ConsentTypeEnum, CustomerStatusEnum, LanguageEnum


class CustomerCreate(BaseModel):
    """Schema for registering a new customer record."""

    model_config = ConfigDict(from_attributes=True)

    phone_hash: str = Field(..., min_length=64, max_length=64, description="SHA-256 phone hash")
    phone_masked: str = Field(..., min_length=5, max_length=20, description="Masked telephone representation")
    applicant_name: Optional[str] = Field(default=None, max_length=100)
    preferred_language: LanguageEnum = Field(default=LanguageEnum.KANNADA)
    status: CustomerStatusEnum = Field(default=CustomerStatusEnum.ACTIVE)


class CustomerResponse(BaseModel):
    """Safe schema for reading customer details (zero sensitive PII exposed)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone_masked: str
    applicant_name: Optional[str] = None
    preferred_language: LanguageEnum
    status: CustomerStatusEnum
    created_at: datetime.datetime
    updated_at: datetime.datetime


class CustomerConsentCreate(BaseModel):
    """Schema for recording a granular customer privacy consent decision."""

    model_config = ConfigDict(from_attributes=True)

    customer_id: uuid.UUID
    session_id: Optional[uuid.UUID] = None
    consent_type: ConsentTypeEnum
    is_granted: bool
    captured_channel: CapturedChannelEnum
    notes: Optional[str] = None


class CustomerConsentResponse(BaseModel):
    """Schema for reviewing customer consent audit trails."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    session_id: Optional[uuid.UUID] = None
    consent_type: ConsentTypeEnum
    is_granted: bool
    captured_channel: CapturedChannelEnum
    consent_timestamp: datetime.datetime
    revoked_at: Optional[datetime.datetime] = None
