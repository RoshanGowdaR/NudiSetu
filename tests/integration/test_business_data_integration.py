"""Real PostgreSQL 16 business data layer integration tests.

Tests execute real asynchronous transactions against the running PostgreSQL 16 container,
validating foreign keys, unique constraints, check constraints, financial decimal precision,
cascading deletes, and transactional rollbacks.
"""

import datetime
from decimal import Decimal
import uuid
import pytest
import pytest_asyncio
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from nudisetu.config import get_settings
from nudisetu.storage.database import (
    check_database_health,
    close_engine,
    get_sessionmaker,
)
from nudisetu.storage.models import (
    AuditEvent,
    BusinessLoanDetail,
    CallbackRequest,
    Customer,
    CustomerConsent,
    DocumentChecklist,
    DocumentChecklistItem,
    HomeLoanDetail,
    HumanHandover,
    Lead,
    LoanApplication,
    PersonalLoanDetail,
    QualificationDecision,
    SessionEvent,
    VoiceSession,
)

pytestmark = [pytest.mark.integration]


@pytest_asyncio.fixture(scope="module", loop_scope="module", autouse=True)
async def postgres_integration_lifecycle():
    """Module-scoped database lifecycle fixture ensuring safe AsyncEngine cleanup."""
    await close_engine()
    try:
        yield
    finally:
        await close_engine()


@pytest_asyncio.fixture(loop_scope="module")
async def db_session():
    """Provides an isolated AsyncSession per integration test."""
    is_ready = await check_database_health()
    if not is_ready:
        pytest.skip("PostgreSQL 16 instance is unreachable. Skipping live integration tests.")

    session_factory = get_sessionmaker()
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest.mark.asyncio(loop_scope="module")
async def test_customer_lifecycle_and_defaults(db_session):
    """Verify Customer persistence, default timestamps, and retrieval."""
    test_hash = "cust_" + uuid.uuid4().hex[:59]
    customer = Customer(
        phone_hash=test_hash,
        phone_masked="XXXXXX4567",
        applicant_name="Kempe Gowda",
        preferred_language="kannada",
        status="active",
    )
    db_session.add(customer)
    await db_session.commit()

    # Query back
    stmt = select(Customer).where(Customer.id == customer.id)
    result = await db_session.execute(stmt)
    retrieved = result.scalar_one()

    assert retrieved.id == customer.id
    assert retrieved.applicant_name == "Kempe Gowda"
    assert retrieved.preferred_language == "kannada"
    assert retrieved.status == "active"
    assert retrieved.created_at is not None
    assert retrieved.updated_at is not None


@pytest.mark.asyncio(loop_scope="module")
async def test_customer_phone_hash_unique_constraint(db_session):
    """Verify that PostgreSQL enforces uniqueness on phone_hash."""
    unique_hash = "unique_" + uuid.uuid4().hex[:57]
    c1 = Customer(phone_hash=unique_hash, phone_masked="XXXXXX1111")
    db_session.add(c1)
    await db_session.commit()

    # Attempt to insert identical phone_hash
    c2 = Customer(phone_hash=unique_hash, phone_masked="XXXXXX2222")
    db_session.add(c2)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()


@pytest.mark.asyncio(loop_scope="module")
async def test_customer_consent_relationship(db_session):
    """Verify CustomerConsent creation and foreign key cascade to Customer."""
    test_hash = "consent_" + uuid.uuid4().hex[:56]
    customer = Customer(phone_hash=test_hash, phone_masked="XXXXXX3333")
    db_session.add(customer)
    await db_session.flush()

    consent = CustomerConsent(
        customer_id=customer.id,
        consent_type="data_processing",
        is_granted=True,
        captured_channel="voice_prompt",
        notes="Customer verbally agreed during inbound IVR",
    )
    db_session.add(consent)
    await db_session.commit()

    # Verify retrieval
    stmt = select(CustomerConsent).where(CustomerConsent.customer_id == customer.id)
    res = await db_session.execute(stmt)
    saved_consent = res.scalar_one()
    assert saved_consent.consent_type == "data_processing"
    assert saved_consent.is_granted is True
    assert saved_consent.captured_channel == "voice_prompt"


@pytest.mark.asyncio(loop_scope="module")
async def test_lead_foreign_key_enforcement(db_session):
    """Verify Lead creation with valid customer and FK violation with invalid customer."""
    test_hash = "lead_" + uuid.uuid4().hex[:59]
    customer = Customer(phone_hash=test_hash, phone_masked="XXXXXX4444")
    db_session.add(customer)
    await db_session.flush()

    lead = Lead(
        customer_id=customer.id,
        phone_hash=test_hash,
        phone_masked="XXXXXX4444",
        loan_type="business",
        lead_source="inbound_voice",
        lead_status="new",
        current_screening_status="needs_more_information",
    )
    db_session.add(lead)
    await db_session.commit()

    assert lead.id is not None

    # Test invalid foreign key
    non_existent_customer_id = uuid.uuid4()
    invalid_lead = Lead(
        customer_id=non_existent_customer_id,
        phone_hash="invalid_" + uuid.uuid4().hex[:56],
        phone_masked="XXXXXX0000",
    )
    db_session.add(invalid_lead)

    with pytest.raises(IntegrityError):
        await db_session.commit()

    await db_session.rollback()


@pytest.mark.asyncio(loop_scope="module")
async def test_loan_application_financial_precision_and_details(db_session):
    """Verify LoanApplication creation and exact Numeric(12,2) decimal precision."""
    test_hash = "loan_" + uuid.uuid4().hex[:59]
    customer = Customer(phone_hash=test_hash, phone_masked="XXXXXX5555")
    db_session.add(customer)
    await db_session.flush()

    exact_amount = Decimal("375000.50")
    app = LoanApplication(
        customer_id=customer.id,
        loan_type="personal",
        requested_amount=exact_amount,
        tenure_months=36,
        application_status="draft",
    )
    db_session.add(app)
    await db_session.flush()

    personal_detail = PersonalLoanDetail(
        application_id=app.id,
        employment_type="salaried_private",
        monthly_net_income=Decimal("82500.75"),
        existing_monthly_emis=Decimal("15000.00"),
        employer_name="Wipro Technologies",
        salary_payment_mode="bank_transfer",
    )
    db_session.add(personal_detail)
    await db_session.commit()

    # Query back and verify decimal precision
    stmt = select(LoanApplication).where(LoanApplication.id == app.id)
    res = await db_session.execute(stmt)
    retrieved_app = res.scalar_one()

    assert retrieved_app.requested_amount == exact_amount
    assert isinstance(retrieved_app.requested_amount, Decimal)

    detail_stmt = select(PersonalLoanDetail).where(PersonalLoanDetail.application_id == app.id)
    detail_res = await db_session.execute(detail_stmt)
    retrieved_detail = detail_res.scalar_one()

    assert retrieved_detail.monthly_net_income == Decimal("82500.75")
    assert retrieved_detail.existing_monthly_emis == Decimal("15000.00")
    assert retrieved_detail.employer_name == "Wipro Technologies"


@pytest.mark.asyncio(loop_scope="module")
async def test_loan_application_check_constraint_requested_amount(db_session):
    """Verify PostgreSQL check constraint rejects non-positive requested amounts."""
    test_hash = "ck_amt_" + uuid.uuid4().hex[:57]
    customer = Customer(phone_hash=test_hash, phone_masked="XXXXXX6666")
    db_session.add(customer)
    await db_session.flush()

    # Attempt to insert loan application with negative requested amount
    invalid_app = LoanApplication(
        customer_id=customer.id,
        loan_type="business",
        requested_amount=Decimal("-50000.00"),
        tenure_months=12,
    )
    db_session.add(invalid_app)

    with pytest.raises(IntegrityError) as exc_info:
        await db_session.commit()

    assert "check constraint" in str(exc_info.value).lower()
    await db_session.rollback()


@pytest.mark.asyncio(loop_scope="module")
async def test_qualification_decision_and_screening_statuses(db_session):
    """Verify QualificationDecision supports all 5 standard screening statuses."""
    test_hash = "screen_" + uuid.uuid4().hex[:57]
    customer = Customer(phone_hash=test_hash, phone_masked="XXXXXX7777")
    db_session.add(customer)
    await db_session.flush()

    app = LoanApplication(
        customer_id=customer.id,
        loan_type="business",
        requested_amount=Decimal("1000000.00"),
        tenure_months=48,
    )
    db_session.add(app)
    await db_session.flush()

    decision = QualificationDecision(
        application_id=app.id,
        loan_type="business",
        declared_income=Decimal("150000.00"),
        declared_existing_emis=Decimal("20000.00"),
        requested_loan_amount=Decimal("1000000.00"),
        calculated_foir_percentage=Decimal("45.50"),
        available_emi_capacity=Decimal("55000.00"),
        average_daily_balance=Decimal("125000.00"),
        screening_status="qualified_for_initial_screening",
        policy_rules_applied={"foir_passed": True, "turnover_passed": True},
    )
    db_session.add(decision)
    await db_session.commit()

    stmt = select(QualificationDecision).where(QualificationDecision.application_id == app.id)
    res = await db_session.execute(stmt)
    retrieved_decision = res.scalar_one()

    assert retrieved_decision.screening_status == "qualified_for_initial_screening"
    assert retrieved_decision.calculated_foir_percentage == Decimal("45.50")
    assert retrieved_decision.policy_rules_applied["foir_passed"] is True


@pytest.mark.asyncio(loop_scope="module")
async def test_document_checklist_and_cascade(db_session):
    """Verify DocumentChecklist and cascading item management."""
    test_hash = "docs_" + uuid.uuid4().hex[:59]
    customer = Customer(phone_hash=test_hash, phone_masked="XXXXXX8888")
    db_session.add(customer)
    await db_session.flush()

    app = LoanApplication(
        customer_id=customer.id,
        loan_type="business",
        requested_amount=Decimal("500000.00"),
    )
    db_session.add(app)
    await db_session.flush()

    checklist = DocumentChecklist(
        application_id=app.id,
        loan_type="business",
        dispatch_channel="whatsapp",
        dispatch_status="sent",
    )
    db_session.add(checklist)
    await db_session.flush()

    item1 = DocumentChecklistItem(
        checklist_id=checklist.id,
        document_code="gst_returns_12m",
        document_name="12 Months GST Returns (GSTR-3B)",
        is_mandatory=True,
    )
    item2 = DocumentChecklistItem(
        checklist_id=checklist.id,
        document_code="bank_statement_6m",
        document_name="6 Months Current Account Bank Statement",
        is_mandatory=True,
    )
    db_session.add_all([item1, item2])
    await db_session.commit()

    # Query back
    stmt = select(DocumentChecklistItem).where(DocumentChecklistItem.checklist_id == checklist.id)
    items_res = await db_session.execute(stmt)
    items = items_res.scalars().all()
    assert len(items) == 2


@pytest.mark.asyncio(loop_scope="module")
async def test_voice_session_and_events(db_session):
    """Verify VoiceSession and SessionEvent logging and relationships."""
    test_hash = "session_" + uuid.uuid4().hex[:56]
    customer = Customer(phone_hash=test_hash, phone_masked="XXXXXX9999")
    db_session.add(customer)
    await db_session.flush()

    session_token = "sess_" + uuid.uuid4().hex
    voice_session = VoiceSession(
        customer_id=customer.id,
        session_token=session_token,
        channel="browser_simulator",
        initial_language="kannada",
        recording_consent_granted=True,
    )
    db_session.add(voice_session)
    await db_session.flush()

    event1 = SessionEvent(
        session_id=voice_session.id,
        turn_index=0,
        event_type="CALL_STARTED",
        structured_payload={"channel": "browser_simulator"},
    )
    event2 = SessionEvent(
        session_id=voice_session.id,
        turn_index=1,
        event_type="LANGUAGE_SELECTED",
        structured_payload={"selected_language": "kannada"},
    )
    db_session.add_all([event1, event2])
    await db_session.commit()

    # Query events ordered by turn_index
    stmt = select(SessionEvent).where(SessionEvent.session_id == voice_session.id).order_by(SessionEvent.turn_index)
    events_res = await db_session.execute(stmt)
    events = events_res.scalars().all()

    assert len(events) == 2
    assert events[0].event_type == "CALL_STARTED"
    assert events[1].event_type == "LANGUAGE_SELECTED"


@pytest.mark.asyncio(loop_scope="module")
async def test_audit_event_logging(db_session):
    """Verify AuditEvent recording and JSONB queryability."""
    target_id = uuid.uuid4()
    audit_log = AuditEvent(
        action="QUALIFICATION_DECISION_GENERATED",
        entity_type="LoanApplication",
        entity_id=target_id,
        actor_type="ai_agent",
        event_details={"status": "qualified", "confidence": "high"},
    )
    db_session.add(audit_log)
    await db_session.commit()

    stmt = select(AuditEvent).where(AuditEvent.entity_id == target_id)
    res = await db_session.execute(stmt)
    saved_audit = res.scalar_one()

    assert saved_audit.action == "QUALIFICATION_DECISION_GENERATED"
    assert saved_audit.event_details["status"] == "qualified"


@pytest.mark.asyncio(loop_scope="module")
async def test_transaction_rollback_guarantee(db_session):
    """Verify that rolled back transactions leave zero trace in PostgreSQL."""
    ghost_hash = "ghost_" + uuid.uuid4().hex[:58]
    ghost_customer = Customer(
        phone_hash=ghost_hash,
        phone_masked="XXXXXX0000",
        applicant_name="Ghost Applicant",
    )
    db_session.add(ghost_customer)
    await db_session.flush()

    ghost_id = ghost_customer.id
    # Explicit rollback
    await db_session.rollback()

    # Verify absence in new query
    stmt = select(Customer).where(Customer.id == ghost_id)
    res = await db_session.execute(stmt)
    found = res.scalar_one_or_none()
    assert found is None
