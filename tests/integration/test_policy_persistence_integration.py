"""Real PostgreSQL 16 policy persistence and evaluation integration tests.

Tests execute real asynchronous transactions against the running PostgreSQL 16 container,
validating persistence of qualification decisions, document checklists, audit logs,
and transactional rollback guarantees.
"""

from decimal import Decimal
import uuid
import httpx
import pytest
import pytest_asyncio
from sqlalchemy import select

from nudisetu.main import app
from nudisetu.policy import (
    POLICY_NAME,
    POLICY_VERSION,
    PersonalLoanPolicyInput,
    BusinessLoanPolicyInput,
    HomeLoanPolicyInput,
    evaluate_personal_loan,
    evaluate_business_loan,
    evaluate_home_loan,
    persist_qualification_decision,
)
from nudisetu.storage.database import (
    check_database_health,
    close_engine,
    get_sessionmaker,
)
from nudisetu.storage.models import (
    AuditEvent,
    Customer,
    DocumentChecklist,
    DocumentChecklistItem,
    Lead,
    LoanApplication,
    QualificationDecision,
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
        pytest.skip("PostgreSQL 16 instance is unreachable. Skipping live policy integration tests.")

    session_factory = get_sessionmaker()
    async with session_factory() as session:
        yield session
        await session.rollback()


@pytest.mark.asyncio(loop_scope="module")
async def test_persist_personal_loan_qualification_decision(db_session):
    """Verify persisting a Personal Loan qualification decision and document checklist in PostgreSQL."""
    # 1. Create prerequisite Customer, Lead, and LoanApplication records
    cust_hash = "cust_pol_" + uuid.uuid4().hex[:50]
    customer = Customer(phone_hash=cust_hash, phone_masked="XXXXXX1234", applicant_name="Suresh Kumar")
    db_session.add(customer)
    await db_session.flush()

    lead = Lead(customer_id=customer.id, phone_hash=cust_hash, phone_masked="XXXXXX1234", loan_type="personal")
    db_session.add(lead)
    await db_session.flush()

    app_record = LoanApplication(
        customer_id=customer.id,
        lead_id=lead.id,
        loan_type="personal",
        requested_amount=Decimal("250000.00"),
        tenure_months=36,
    )
    db_session.add(app_record)
    await db_session.flush()

    # 2. Evaluate Personal Loan Policy
    policy_input = PersonalLoanPolicyInput(
        net_monthly_salary=Decimal("45000.00"),
        existing_monthly_emis=Decimal("8000.00"),
        proposed_monthly_emi=Decimal("12000.00"),  # FOIR = 20k / 45k = 44.44% <= 70%
        requested_amount=Decimal("250000.00"),
    )
    evaluation = evaluate_personal_loan(policy_input)

    # 3. Persist via Service
    decision, checklist = await persist_qualification_decision(
        session=db_session,
        application_id=app_record.id,
        evaluation=evaluation,
        lead_id=lead.id,
        actor_type="ai_agent",
        actor_id="voice_agent_01",
    )
    await db_session.commit()

    # 4. Query back and verify QualificationDecision
    stmt = select(QualificationDecision).where(QualificationDecision.id == decision.id)
    res = await db_session.execute(stmt)
    saved_decision = res.scalar_one()

    assert saved_decision.application_id == app_record.id
    assert saved_decision.screening_status == "qualified_for_initial_screening"
    assert saved_decision.calculated_foir_percentage == Decimal("44.44")
    assert saved_decision.available_emi_capacity == Decimal("23500.00")
    assert saved_decision.policy_rules_applied["policy_name"] == POLICY_NAME
    assert saved_decision.policy_rules_applied["policy_version"] == POLICY_VERSION

    # 5. Query back and verify DocumentChecklist and Items
    chk_stmt = select(DocumentChecklist).where(DocumentChecklist.id == checklist.id)
    chk_res = await db_session.execute(chk_stmt)
    saved_chk = chk_res.scalar_one()
    assert saved_chk.loan_type == "personal"

    items_stmt = select(DocumentChecklistItem).where(DocumentChecklistItem.checklist_id == checklist.id)
    items_res = await db_session.execute(items_stmt)
    saved_items = items_res.scalars().all()
    assert len(saved_items) >= 4  # 4 mandatory docs for salary >= 20k + 2 optional

    # 6. Verify AuditEvent was logged
    audit_stmt = select(AuditEvent).where(
        AuditEvent.entity_id == app_record.id,
        AuditEvent.action == "QUALIFICATION_DECISION_RECORDED",
    )
    audit_res = await db_session.execute(audit_stmt)
    saved_audit = audit_res.scalar_one()
    assert saved_audit.actor_type == "ai_agent"
    assert saved_audit.event_details["policy_version"] == POLICY_VERSION


@pytest.mark.asyncio(loop_scope="module")
async def test_persist_business_loan_qualification_decision(db_session):
    """Verify persisting a Business Loan qualification decision with vintage and ADB."""
    cust_hash = "cust_biz_" + uuid.uuid4().hex[:50]
    customer = Customer(phone_hash=cust_hash, phone_masked="XXXXXX5678", applicant_name="Karnataka Traders")
    db_session.add(customer)
    await db_session.flush()

    app_record = LoanApplication(
        customer_id=customer.id,
        loan_type="business",
        requested_amount=Decimal("1500000.00"),
    )
    db_session.add(app_record)
    await db_session.flush()

    policy_input = BusinessLoanPolicyInput(
        monthly_sales=Decimal("1200000.00"),
        average_daily_balance=Decimal("95000.00"),
        registration_vintage_months=48,
        business_type="hotel_restaurant",
    )
    evaluation = evaluate_business_loan(policy_input)

    decision, checklist = await persist_qualification_decision(
        session=db_session,
        application_id=app_record.id,
        evaluation=evaluation,
    )
    await db_session.commit()

    stmt = select(QualificationDecision).where(QualificationDecision.id == decision.id)
    res = await db_session.execute(stmt)
    saved = res.scalar_one()

    assert saved.screening_status == "qualified_for_initial_screening"
    assert saved.business_vintage_years == Decimal("4.0")
    assert saved.average_daily_balance == Decimal("95000.00")

    # Verify FSSAI food licence is present in checklist items
    items_stmt = select(DocumentChecklistItem).where(DocumentChecklistItem.checklist_id == checklist.id)
    items_res = await db_session.execute(items_stmt)
    doc_codes = [i.document_code for i in items_res.scalars().all()]
    assert "doc_fssai_licence" in doc_codes


@pytest.mark.asyncio(loop_scope="module")
async def test_policy_persistence_transaction_rollback(db_session):
    """Verify that an uncommitted or rolled-back evaluation leaves zero records in PostgreSQL."""
    cust_hash = "cust_ghost_" + uuid.uuid4().hex[:48]
    customer = Customer(phone_hash=cust_hash, phone_masked="XXXXXX0000")
    db_session.add(customer)
    await db_session.flush()

    app_record = LoanApplication(customer_id=customer.id, loan_type="personal", requested_amount=Decimal("100000.00"))
    db_session.add(app_record)
    await db_session.flush()

    policy_input = PersonalLoanPolicyInput(net_monthly_salary=Decimal("30000.00"))
    evaluation = evaluate_personal_loan(policy_input)

    decision, _ = await persist_qualification_decision(
        session=db_session,
        application_id=app_record.id,
        evaluation=evaluation,
    )
    decision_id = decision.id

    # Explicitly rollback transaction
    await db_session.rollback()

    # Query back in fresh transaction
    stmt = select(QualificationDecision).where(QualificationDecision.id == decision_id)
    res = await db_session.execute(stmt)
    assert res.scalar_one_or_none() is None


@pytest.mark.asyncio(loop_scope="module")
async def test_internal_policy_evaluation_endpoint():
    """Verify internal development evaluation HTTP endpoint via httpx ASGITransport."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        # 1. Personal Loan Evaluation
        payload = {
            "net_monthly_salary": "50000.00",
            "existing_monthly_emis": "10000.00",
            "proposed_monthly_emi": "15000.00",
        }
        resp = await client.post("/internal/policy/evaluate?loan_type=personal", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["screening_status"] == "qualified_for_initial_screening"
        assert data["policy_name"] == POLICY_NAME
        assert data["policy_version"] == POLICY_VERSION

        # 2. Unsupported Product Evaluation
        resp_unsupported = await client.post("/internal/policy/evaluate?loan_type=crypto_loan", json={})
        assert resp_unsupported.status_code == 200
        unsupported_data = resp_unsupported.json()
        assert unsupported_data["screening_status"] == "unsupported_product_or_lender"
