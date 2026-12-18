"""Unit tests for NudiSetu SQLAlchemy 2.0 ORM models and constraints definition."""

from decimal import Decimal
import uuid
import pytest
from sqlalchemy import inspect

from nudisetu.storage.models import (
    Base,
    Customer,
    CustomerConsent,
    Lead,
    LoanApplication,
    PersonalLoanDetail,
    BusinessLoanDetail,
    HomeLoanDetail,
    VoiceSession,
    SessionEvent,
    QualificationDecision,
    DocumentChecklist,
    DocumentChecklistItem,
    CallbackRequest,
    HumanHandover,
    AuditEvent,
)


class TestModelTableNames:
    """Verify all 15 business models map to correct table names."""

    def test_all_15_tablenames(self):
        expected_tables = {
            Customer: "customers",
            CustomerConsent: "customer_consents",
            Lead: "leads",
            LoanApplication: "loan_applications",
            PersonalLoanDetail: "personal_loan_details",
            BusinessLoanDetail: "business_loan_details",
            HomeLoanDetail: "home_loan_details",
            VoiceSession: "voice_sessions",
            SessionEvent: "session_events",
            QualificationDecision: "qualification_decisions",
            DocumentChecklist: "document_checklists",
            DocumentChecklistItem: "document_checklist_items",
            CallbackRequest: "callback_requests",
            HumanHandover: "human_handovers",
            AuditEvent: "audit_events",
        }

        for model_cls, expected_name in expected_tables.items():
            assert model_cls.__tablename__ == expected_name


class TestModelInstantiation:
    """Verify in-memory model instantiation and default attribute assignment."""

    def test_customer_instantiation(self):
        cust_id = uuid.uuid4()
        c = Customer(
            id=cust_id,
            phone_hash="b" * 64,
            phone_masked="XXXXXX1122",
            applicant_name="Basavaraj Bommai",
            preferred_language="kannada",
            status="active",
        )
        assert c.id == cust_id
        assert c.applicant_name == "Basavaraj Bommai"
        assert c.status == "active"
        assert c.preferred_language == "kannada"

    def test_lead_instantiation(self):
        cust_id = uuid.uuid4()
        lead = Lead(
            customer_id=cust_id,
            phone_hash="c" * 64,
            phone_masked="XXXXXX3344",
            lead_source="inbound_voice",
            lead_status="new",
            loan_type="business",
            current_screening_status="needs_more_information",
        )
        assert lead.customer_id == cust_id
        assert lead.lead_source == "inbound_voice"
        assert lead.lead_status == "new"

    def test_loan_application_instantiation(self):
        cust_id = uuid.uuid4()
        app = LoanApplication(
            customer_id=cust_id,
            loan_type="business",
            requested_amount=Decimal("500000.00"),
            tenure_months=36,
            application_status="draft",
        )
        assert app.loan_type == "business"
        assert app.requested_amount == Decimal("500000.00")
        assert app.tenure_months == 36

    def test_audit_event_instantiation(self):
        event_id = uuid.uuid4()
        event = AuditEvent(
            action="customer_created",
            entity_type="Customer",
            entity_id=event_id,
            actor_type="system",
            event_details={"action": "test_create"},
        )
        assert event.action == "customer_created"
        assert event.entity_id == event_id
        assert event.event_details == {"action": "test_create"}


class TestModelMetadataConstraints:
    """Verify constraint naming convention is attached to MetaData."""

    def test_metadata_naming_convention(self):
        convention = Base.metadata.naming_convention
        assert convention.get("ix") == "ix_%(column_0_label)s"
        assert convention.get("uq") == "uq_%(table_name)s_%(column_0_name)s"
        assert convention.get("ck") == "ck_%(table_name)s_%(constraint_name)s"
        assert convention.get("fk") == "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"
        assert convention.get("pk") == "pk_%(table_name)s"
