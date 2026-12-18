"""Pydantic schemas for Callback Requests and Live Human Handover events."""

import datetime
from typing import Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import CallbackStatusEnum, HandoverStatusEnum, LanguageEnum


class CallbackRequestCreate(BaseModel):
    """Schema for scheduling a customer callback."""

    model_config = ConfigDict(from_attributes=True)

    customer_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    requested_callback_time: Optional[datetime.datetime] = None
    contact_number_masked: str = Field(..., max_length=20)
    customer_preferred_language: LanguageEnum = Field(default=LanguageEnum.KANNADA)
    handover_reason: str = Field(..., max_length=150)


class CallbackRequestResponse(BaseModel):
    """Schema for reading callback appointment records."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    requested_callback_time: Optional[datetime.datetime] = None
    contact_number_masked: str
    customer_preferred_language: LanguageEnum
    handover_reason: str
    status: CallbackStatusEnum
    assigned_officer_id: Optional[str] = None
    created_at: datetime.datetime
    resolved_at: Optional[datetime.datetime] = None


class HumanHandoverCreate(BaseModel):
    """Schema for initiating a live agent queue or SIP transfer."""

    model_config = ConfigDict(from_attributes=True)

    customer_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    reason: str = Field(..., max_length=150)
    sip_transfer_endpoint: Optional[str] = Field(default=None, max_length=100)


class HumanHandoverResponse(BaseModel):
    """Schema for tracking human loan officer handover state."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    session_id: Optional[uuid.UUID] = None
    reason: str
    status: HandoverStatusEnum
    assigned_officer_id: Optional[str] = None
    sip_transfer_endpoint: Optional[str] = None
    transferred_at: datetime.datetime
    completed_at: Optional[datetime.datetime] = None
