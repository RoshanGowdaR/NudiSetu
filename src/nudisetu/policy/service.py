"""Persistence service for policy evaluation decisions, checklists, and audit trails."""

from typing import Optional, Tuple
import uuid
from sqlalchemy.ext.asyncio import AsyncSession

from nudisetu.policy.schemas import PolicyEvaluationResult
from nudisetu.storage.models import (
    AuditEvent,
    DocumentChecklist,
    DocumentChecklistItem,
    QualificationDecision,
)


async def persist_qualification_decision(
    session: AsyncSession,
    application_id: uuid.UUID,
    evaluation: PolicyEvaluationResult,
    lead_id: Optional[uuid.UUID] = None,
    voice_session_id: Optional[uuid.UUID] = None,
    actor_type: str = "ai_agent",
    actor_id: Optional[str] = None,
) -> Tuple[QualificationDecision, DocumentChecklist]:
    """Persist deterministic qualification screening results to PostgreSQL.

    Executes atomically inside the provided AsyncSession transaction:
    1. Writes QualificationDecision record (with versioned policy parameters).
    2. Writes DocumentChecklist and individual DocumentChecklistItem records.
    3. Writes AuditEvent logging the screening event without leaking PII.
    """
    # 1. Structure Policy Rules Applied Metadata (JSONB)
    rules_payload = {
        "policy_name": evaluation.policy_name,
        "policy_version": evaluation.policy_version,
        "rule_outcomes": evaluation.rule_outcomes,
        "review_flags": evaluation.review_flags,
        "rejection_reasons": evaluation.rejection_reasons,
        "missing_fields": evaluation.missing_fields,
        "indicative_guidance": {
            "interest_rate": str(evaluation.indicative_interest_rate_guidance)
            if evaluation.indicative_interest_rate_guidance
            else None,
            "tenure_months_min": evaluation.indicative_tenure_months_min,
            "tenure_months_max": evaluation.indicative_tenure_months_max,
            "loan_envelope_min": str(evaluation.indicative_loan_envelope_min)
            if evaluation.indicative_loan_envelope_min
            else None,
            "loan_envelope_max": str(evaluation.indicative_loan_envelope_max)
            if evaluation.indicative_loan_envelope_max
            else None,
        },
        "disclaimer": evaluation.disclaimer,
    }

    decision = QualificationDecision(
        application_id=application_id,
        lead_id=lead_id,
        session_id=voice_session_id,
        loan_type=evaluation.loan_type,
        declared_income=evaluation.declared_income,
        declared_existing_emis=evaluation.declared_existing_emis,
        requested_loan_amount=evaluation.requested_loan_amount,
        calculated_foir_percentage=evaluation.calculated_foir_percentage,
        available_emi_capacity=evaluation.available_emi_capacity,
        indicative_ltv_percentage=evaluation.indicative_ltv_percentage,
        business_vintage_years=evaluation.business_vintage_years,
        average_daily_balance=evaluation.average_daily_balance,
        screening_status=evaluation.screening_status.value,
        policy_rules_applied=rules_payload,
        evaluated_at=evaluation.evaluated_at,
    )
    session.add(decision)
    await session.flush()

    # 2. Persist Document Checklist Header
    mandatory_dicts = [d.model_dump() for d in evaluation.checklist.mandatory_documents]
    optional_dicts = [d.model_dump() for d in evaluation.checklist.optional_documents]

    checklist = DocumentChecklist(
        application_id=application_id,
        lead_id=lead_id,
        loan_type=evaluation.loan_type,
        mandatory_documents=mandatory_dicts,
        optional_documents=optional_dicts,
        dispatch_channel="none",
        dispatch_status="pending",
        generated_at=evaluation.evaluated_at,
    )
    session.add(checklist)
    await session.flush()

    # 3. Persist Itemized Checklist Items
    for item in evaluation.checklist.mandatory_documents:
        session.add(
            DocumentChecklistItem(
                checklist_id=checklist.id,
                document_code=item.document_code,
                document_name=item.document_name,
                is_mandatory=True,
                submission_status="pending",
                verification_status="unverified",
            )
        )

    for item in evaluation.checklist.optional_documents:
        session.add(
            DocumentChecklistItem(
                checklist_id=checklist.id,
                document_code=item.document_code,
                document_name=item.document_name,
                is_mandatory=False,
                submission_status="pending",
                verification_status="unverified",
            )
        )

    # 4. Log Immutable Audit Event
    audit_log = AuditEvent(
        action="QUALIFICATION_DECISION_RECORDED",
        entity_type="LoanApplication",
        entity_id=application_id,
        actor_type=actor_type,
        actor_id=actor_id,
        event_details={
            "policy_version": evaluation.policy_version,
            "loan_type": evaluation.loan_type,
            "screening_status": evaluation.screening_status.value,
            "decision_id": str(decision.id),
            "checklist_id": str(checklist.id),
        },
        created_at=evaluation.evaluated_at,
    )
    session.add(audit_log)

    return decision, checklist
