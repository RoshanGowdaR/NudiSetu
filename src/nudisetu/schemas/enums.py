"""Controlled enums for NudiSetu domain models and schemas."""

from enum import Enum


class LanguageEnum(str, Enum):
    KANNADA = "kannada"
    ENGLISH = "english"
    KANGLISH = "kanglish"


class CustomerStatusEnum(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    BLOCKED = "blocked"


class LoanTypeEnum(str, Enum):
    PERSONAL = "personal"
    BUSINESS = "business"
    HOME = "home"
    UNSPECIFIED = "unspecified"


class LeadSourceEnum(str, Enum):
    INBOUND_VOICE = "inbound_voice"
    BROWSER_SIMULATOR = "browser_simulator"
    PARTNER_REFERRAL = "partner_referral"
    DIRECT_WEB = "direct_web"


class LeadStatusEnum(str, Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    QUALIFIED = "qualified"
    DISQUALIFIED = "disqualified"
    HANDED_OVER = "handed_over"
    CONVERTED = "converted"
    CLOSED = "closed"


class ScreeningStatusEnum(str, Enum):
    QUALIFIED = "qualified_for_initial_screening"
    NOT_QUALIFIED = "not_qualified_for_initial_screening"
    NEEDS_MORE_INFO = "needs_more_information"
    MANUAL_REVIEW = "manual_review"
    UNSUPPORTED = "unsupported_product_or_lender"


class ApplicationStatusEnum(str, Enum):
    DRAFT = "draft"
    SCREENING_IN_PROGRESS = "screening_in_progress"
    SCREENED = "screened"
    DOCUMENTS_PENDING = "documents_pending"
    READY_FOR_REVIEW = "ready_for_review"
    HANDED_OVER = "handed_over"
    CLOSED = "closed"


class ConsentTypeEnum(str, Enum):
    CALL_INTERACTION = "call_interaction"
    VOICE_RECORDING = "voice_recording"
    TRANSCRIPT_RETENTION = "transcript_retention"
    THIRD_PARTY_HANDOVER = "third_party_handover"
    DATA_PROCESSING = "data_processing"


class CapturedChannelEnum(str, Enum):
    VOICE_PROMPT = "voice_prompt"
    BROWSER_SIMULATOR = "browser_simulator"
    SMS_OPT_IN = "sms_opt_in"
    WRITTEN_CONSENT = "written_consent"


class DispatchChannelEnum(str, Enum):
    WHATSAPP = "whatsapp"
    SMS = "sms"
    NONE = "none"


class DispatchStatusEnum(str, Enum):
    PENDING = "pending"
    SENT = "sent"
    FAILED = "failed"


class DocumentSubmissionStatusEnum(str, Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    EXEMPTED = "exempted"
    REJECTED = "rejected"


class DocumentVerificationStatusEnum(str, Enum):
    UNVERIFIED = "unverified"
    VERIFIED_VALID = "verified_valid"
    VERIFIED_INVALID = "verified_invalid"
    REQUIRES_REUPLOAD = "requires_reupload"


class CallbackStatusEnum(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    RESOLVED = "resolved"
    CANCELLED = "cancelled"


class HandoverStatusEnum(str, Enum):
    REQUESTED = "requested"
    QUEUED = "queued"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ActorTypeEnum(str, Enum):
    SYSTEM = "system"
    AI_AGENT = "ai_agent"
    LOAN_OFFICER = "loan_officer"
    CUSTOMER = "customer"
