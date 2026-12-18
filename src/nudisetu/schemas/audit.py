"""Pydantic schemas for System Audit Event records."""

import datetime
from typing import Any, Dict, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import ActorTypeEnum


class AuditEventCreate(BaseModel):
    """Schema for appending an operational audit event."""

    model_config = ConfigDict(from_attributes=True)

    action: str = Field(..., max_length=100)
    entity_type: str = Field(..., max_length=50)
    entity_id: uuid.UUID
    actor_type: ActorTypeEnum
    actor_id: Optional[str] = Field(default=None, max_length=64)
    ip_address: Optional[str] = Field(default=None, max_length=45)
    event_details: Dict[str, Any] = Field(default_factory=dict)


class AuditEventResponse(BaseModel):
    """Schema for reading audit logs."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    entity_type: str
    entity_id: uuid.UUID
    actor_type: ActorTypeEnum
    actor_id: Optional[str] = None
    ip_address: Optional[str] = None
    event_details: Dict[str, Any]
    created_at: datetime.datetime
