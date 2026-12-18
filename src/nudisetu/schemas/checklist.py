"""Pydantic schemas for Document Checklist generation and item tracking."""

import datetime
from typing import Any, List, Optional
import uuid
from pydantic import BaseModel, ConfigDict, Field

from nudisetu.schemas.enums import (
    DispatchChannelEnum,
    DispatchStatusEnum,
    DocumentSubmissionStatusEnum,
    DocumentVerificationStatusEnum,
    LoanTypeEnum,
)


class DocumentChecklistItemResponse(BaseModel):
    """Schema for individual document checklist requirement items."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    checklist_id: uuid.UUID
    document_code: str
    document_name: str
    is_mandatory: bool
    submission_status: DocumentSubmissionStatusEnum
    verification_status: DocumentVerificationStatusEnum
    last_updated_at: datetime.datetime


class DocumentChecklistResponse(BaseModel):
    """Schema for document checklist dispatch overview."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    lead_id: Optional[uuid.UUID] = None
    loan_type: LoanTypeEnum
    mandatory_documents: List[Any]
    optional_documents: List[Any]
    dispatch_channel: DispatchChannelEnum
    dispatch_status: DispatchStatusEnum
    dispatch_reference_id: Optional[str] = None
    generated_at: datetime.datetime
    items: List[DocumentChecklistItemResponse] = Field(default_factory=list)
