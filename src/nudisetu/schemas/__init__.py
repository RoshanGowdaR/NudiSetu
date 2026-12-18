"""Pydantic validation schemas package for NudiSetu domain models."""

from nudisetu.schemas.audit import AuditEventCreate, AuditEventResponse
from nudisetu.schemas.checklist import (
    DocumentChecklistItemResponse,
    DocumentChecklistResponse,
)
from nudisetu.schemas.customer import (
    CustomerConsentCreate,
    CustomerConsentResponse,
    CustomerCreate,
    CustomerResponse,
)
from nudisetu.schemas.enums import (
    ActorTypeEnum,
    ApplicationStatusEnum,
    CallbackStatusEnum,
    CapturedChannelEnum,
    ConsentTypeEnum,
    CustomerStatusEnum,
    DispatchChannelEnum,
    DispatchStatusEnum,
    DocumentSubmissionStatusEnum,
    DocumentVerificationStatusEnum,
    HandoverStatusEnum,
    LanguageEnum,
    LeadSourceEnum,
    LeadStatusEnum,
    LoanTypeEnum,
    ScreeningStatusEnum,
)
from nudisetu.schemas.handover import (
    CallbackRequestCreate,
    CallbackRequestResponse,
    HumanHandoverCreate,
    HumanHandoverResponse,
)
from nudisetu.schemas.lead import LeadCreate, LeadResponse
from nudisetu.schemas.loan_application import (
    BusinessDetailSchema,
    HomeDetailSchema,
    LoanApplicationCreate,
    LoanApplicationResponse,
    PersonalDetailSchema,
)
from nudisetu.schemas.screening import (
    QualificationDecisionCreate,
    QualificationDecisionResponse,
)
from nudisetu.schemas.session import (
    SessionEventCreate,
    SessionEventResponse,
    VoiceSessionCreate,
    VoiceSessionResponse,
)

__all__ = [
    # Enums
    "LanguageEnum",
    "CustomerStatusEnum",
    "LoanTypeEnum",
    "LeadSourceEnum",
    "LeadStatusEnum",
    "ScreeningStatusEnum",
    "ApplicationStatusEnum",
    "ConsentTypeEnum",
    "CapturedChannelEnum",
    "DispatchChannelEnum",
    "DispatchStatusEnum",
    "DocumentSubmissionStatusEnum",
    "DocumentVerificationStatusEnum",
    "CallbackStatusEnum",
    "HandoverStatusEnum",
    "ActorTypeEnum",
    # Customer & Consent
    "CustomerCreate",
    "CustomerResponse",
    "CustomerConsentCreate",
    "CustomerConsentResponse",
    # Lead
    "LeadCreate",
    "LeadResponse",
    # Loan Application & Details
    "PersonalDetailSchema",
    "BusinessDetailSchema",
    "HomeDetailSchema",
    "LoanApplicationCreate",
    "LoanApplicationResponse",
    # Voice Session & Events
    "VoiceSessionCreate",
    "VoiceSessionResponse",
    "SessionEventCreate",
    "SessionEventResponse",
    # Screening
    "QualificationDecisionCreate",
    "QualificationDecisionResponse",
    # Checklist
    "DocumentChecklistResponse",
    "DocumentChecklistItemResponse",
    # Handover & Callbacks
    "CallbackRequestCreate",
    "CallbackRequestResponse",
    "HumanHandoverCreate",
    "HumanHandoverResponse",
    # Audit
    "AuditEventCreate",
    "AuditEventResponse",
]
