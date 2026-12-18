"""Pydantic schemas for Voice Session metadata and Session Events."""

import datetime
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import LanguageEnum


class VoiceSessionCreate(BaseModel):
    """Schema for initializing voice session metadata."""

    model_config = ConfigDict(from_attributes=True)

    customer_id: Optional[uuid.UUID] = None
    lead_id: Optional[uuid.UUID] = None
    session_token: str = Field(..., max_length=64)
    channel: str = Field(default="browser_simulator")
    initial_language: LanguageEnum = Field(default=LanguageEnum.KANNADA)
    recording_consent_granted: bool = Field(default=False)
    transcript_retention_consent: bool = Field(default=False)


class VoiceSessionResponse(BaseModel):
    """Schema for reviewing voice session metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    lead_id: Optional[uuid.UUID] = None
    session_token: str
    channel: str
    initial_language: LanguageEnum
    recording_consent_granted: bool
    transcript_retention_consent: bool
    terminal_state: str
    total_turns: int
    total_duration_seconds: int
    human_handover_requested: bool
    started_at: datetime.datetime
    ended_at: Optional[datetime.datetime] = None


class SessionEventCreate(BaseModel):
    """Schema for logging minimal structured events."""

    model_config = ConfigDict(from_attributes=True)

    session_id: uuid.UUID
    turn_index: int = Field(..., ge=0)
    event_type: str = Field(..., max_length=50)
    structured_payload: Dict[str, Any] = Field(default_factory=dict)
    pii_redaction_verified: bool = Field(default=True)


class SessionEventResponse(BaseModel):
    """Schema for reading session event logs."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    turn_index: int
    event_type: str
    structured_payload: Dict[str, Any]
    pii_redaction_verified: bool
    created_at: datetime.datetime
