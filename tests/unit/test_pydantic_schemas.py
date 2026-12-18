"""Unit tests for NudiSetu Pydantic v2 schemas and validation logic."""

from decimal import Decimal
import uuid
import pytest
from pydantic import ValidationError

from nudisetu.schemas.enums import (
    ApplicationStatusEnum,
    CallbackStatusEnum,
    CapturedChannelEnum,
    ConsentTypeEnum,
    CustomerStatusEnum,
    HandoverStatusEnum,
    LanguageEnum,
    LeadSourceEnum,
    LeadStatusEnum,
    LoanTypeEnum,
    ScreeningStatusEnum,
)
from nudisetu.schemas.customer import CustomerCreate, CustomerResponse, CustomerConsentCreate
from nudisetu.schemas.lead import LeadCreate, LeadResponse
from nudisetu.schemas.loan_application import (
    BusinessDetailSchema,
    HomeDetailSchema,
    LoanApplicationCreate,
    LoanApplicationResponse,
    PersonalDetailSchema,
)
from nudisetu.schemas.screening import QualificationDecisionCreate
from nudisetu.schemas.session import VoiceSessionCreate, SessionEventCreate
from nudisetu.schemas.handover import CallbackRequestCreate, HumanHandoverCreate


class TestEnums:
    """Verify that domain enums contain all mandatory values."""

    def test_language_enum(self):
        assert LanguageEnum.KANNADA.value == "kannada"
        assert LanguageEnum.ENGLISH.value == "english"
        assert LanguageEnum.KANGLISH.value == "kanglish"

    def test_customer_status_enum(self):
        assert CustomerStatusEnum.ACTIVE.value == "active"
        assert CustomerStatusEnum.INACTIVE.value == "inactive"
        assert CustomerStatusEnum.BLOCKED.value == "blocked"

    def test_loan_type_enum(self):
        assert LoanTypeEnum.PERSONAL.value == "personal"
        assert LoanTypeEnum.BUSINESS.value == "business"
        assert LoanTypeEnum.HOME.value == "home"

    def test_screening_status_enum(self):
        expected = {
            "qualified_for_initial_screening",
            "not_qualified_for_initial_screening",
            "needs_more_information",
            "manual_review",
            "unsupported_product_or_lender",
        }
        actual = {status.value for status in ScreeningStatusEnum}
        assert actual == expected


class TestCustomerSchemas:
    """Verify Customer Pydantic schemas."""

    def test_customer_create_valid(self):
        valid_hash = "a" * 64
        customer = CustomerCreate(
            phone_hash=valid_hash,
            phone_masked="XXXXXX9876",
            applicant_name="Ramesh Gowda",
            preferred_language=LanguageEnum.KANNADA,
            status=CustomerStatusEnum.ACTIVE,
        )
        assert customer.phone_hash == valid_hash
        assert customer.phone_masked == "XXXXXX9876"
        assert customer.preferred_language == LanguageEnum.KANNADA

    def test_customer_create_invalid_phone_hash_length(self):
        with pytest.raises(ValidationError) as exc_info:
            CustomerCreate(
                phone_hash="short_hash",
                phone_masked="XXXXXX9876",
            )
        assert "String should have at least 64 characters" in str(exc_info.value)

    def test_customer_consent_create_valid(self):
        cust_id = uuid.uuid4()
        consent = CustomerConsentCreate(
            customer_id=cust_id,
            consent_type=ConsentTypeEnum.DATA_PROCESSING,
            is_granted=True,
            captured_channel=CapturedChannelEnum.VOICE_PROMPT,
        )
        assert consent.customer_id == cust_id
        assert consent.is_granted is True
        assert consent.consent_type == ConsentTypeEnum.DATA_PROCESSING


class TestLeadSchemas:
    """Verify Lead Pydantic schemas."""

    def test_lead_create_valid(self):
        cust_id = uuid.uuid4()
        valid_hash = "b" * 64
        lead = LeadCreate(
            customer_id=cust_id,
            phone_hash=valid_hash,
            phone_masked="XXXXXX1234",
            lead_source=LeadSourceEnum.INBOUND_VOICE,
            lead_status=LeadStatusEnum.NEW,
            loan_type=LoanTypeEnum.BUSINESS,
        )
        assert lead.customer_id == cust_id
        assert lead.phone_hash == valid_hash
        assert lead.lead_source == LeadSourceEnum.INBOUND_VOICE
        assert lead.lead_status == LeadStatusEnum.NEW


class TestLoanApplicationSchemas:
    """Verify LoanApplication and detail schemas."""

    def test_loan_application_create_valid_personal(self):
        cust_id = uuid.uuid4()
        lead_id = uuid.uuid4()
        app = LoanApplicationCreate(
            customer_id=cust_id,
            lead_id=lead_id,
            loan_type=LoanTypeEnum.PERSONAL,
            requested_amount=Decimal("150000.00"),
            tenure_months=24,
            personal_details=PersonalDetailSchema(
                employer_name="Infosys",
                monthly_net_income=Decimal("65000.00"),
                employment_type="salaried_private",
            ),
        )
        assert app.requested_amount == Decimal("150000.00")
        assert app.tenure_months == 24
        assert app.personal_details is not None
        assert app.personal_details.employer_name == "Infosys"

    def test_loan_application_rejects_zero_or_negative_amount(self):
        cust_id = uuid.uuid4()
        with pytest.raises(ValidationError):
            LoanApplicationCreate(
                customer_id=cust_id,
                loan_type=LoanTypeEnum.PERSONAL,
                requested_amount=Decimal("0.00"),
                tenure_months=12,
            )

        with pytest.raises(ValidationError):
            LoanApplicationCreate(
                customer_id=cust_id,
                loan_type=LoanTypeEnum.PERSONAL,
                requested_amount=Decimal("-50000.00"),
                tenure_months=12,
            )

    def test_loan_application_rejects_zero_or_negative_tenure(self):
        cust_id = uuid.uuid4()
        with pytest.raises(ValidationError):
            LoanApplicationCreate(
                customer_id=cust_id,
                loan_type=LoanTypeEnum.PERSONAL,
                requested_amount=Decimal("50000.00"),
                tenure_months=0,
            )

    def test_business_loan_detail_valid(self):
        biz = BusinessDetailSchema(
            business_name="Mandya Agro Traders",
            monthly_turnover=Decimal("450000.00"),
            business_type="retail_trader",
            registration_type="udyam",
            registration_vintage_months=36,
        )
        assert biz.business_name == "Mandya Agro Traders"
        assert biz.monthly_turnover == Decimal("450000.00")

    def test_home_loan_detail_valid(self):
        home = HomeDetailSchema(
            estimated_property_value=Decimal("8000000.00"),
            property_type="ready_apartment",
            property_purpose="self_occupancy",
            applicant_income_type="salaried",
            monthly_income=Decimal("120000.00"),
            khata_type="a_khata",
        )
        assert home.estimated_property_value == Decimal("8000000.00")
        assert home.property_type == "ready_apartment"


class TestQualificationDecisionSchemas:
    """Verify QualificationDecision schemas."""

    def test_all_five_screening_statuses_accepted(self):
        app_id = uuid.uuid4()
        for status in ScreeningStatusEnum:
            decision = QualificationDecisionCreate(
                application_id=app_id,
                loan_type=LoanTypeEnum.PERSONAL,
                screening_status=status,
                policy_rules_applied={"rule": "check_passed"},
            )
            assert decision.screening_status == status


class TestSessionAndHandoverSchemas:
    """Verify VoiceSession, Handover and Callback schemas."""

    def test_voice_session_create(self):
        session = VoiceSessionCreate(
            session_token="token_" + ("1" * 50),
            channel="browser_simulator",
            initial_language=LanguageEnum.KANNADA,
        )
        assert session.channel == "browser_simulator"
        assert session.initial_language == LanguageEnum.KANNADA

    def test_callback_request_create(self):
        cust_id = uuid.uuid4()
        cb = CallbackRequestCreate(
            customer_id=cust_id,
            contact_number_masked="XXXXXX1234",
            customer_preferred_language=LanguageEnum.KANNADA,
            handover_reason="Please call back after 4 PM",
        )
        assert cb.customer_id == cust_id
        assert cb.handover_reason == "Please call back after 4 PM"

    def test_human_handover_create(self):
        cust_id = uuid.uuid4()
        handover = HumanHandoverCreate(
            customer_id=cust_id,
            reason="Complex business turnover documentation",
            sip_transfer_endpoint="sip:agent101@nudisetu.local",
        )
        assert handover.sip_transfer_endpoint == "sip:agent101@nudisetu.local"
