"""Deterministic Personal Loan policy engine and qualification evaluator.

CODE DECIDES. LLM SPEAKS.
All formulas, ceilings, document requirements, and screening decisions are computed
deterministically using Python Decimal.
"""

import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Tuple

from nudisetu.policy.constants import (
    FLAG_INDICATIVE_GUIDANCE_ONLY,
    FLAG_MISSING_PROPOSED_EMI,
    FLAG_NEGATIVE_AVAILABLE_EMI,
    PERSONAL_FOIR_CEILING_TIER1,
    PERSONAL_FOIR_CEILING_TIER2,
    PERSONAL_LOAN_INDICATIVE_INTEREST_RATE,
    PERSONAL_SALARY_DOC_THRESHOLD,
    PERSONAL_SALARY_FOIR_TIER_THRESHOLD,
    PERSONAL_TENURE_MONTHS_MAX_TIER1,
    PERSONAL_TENURE_MONTHS_MIN_TIER1,
    PERSONAL_TENURE_MONTHS_TIER2,
    POLICY_NAME,
    POLICY_VERSION,
    STANDARD_POLICY_DISCLAIMER,
)
from nudisetu.policy.schemas import (
    DocumentRequirement,
    PersonalLoanPolicyInput,
    PolicyChecklistResult,
    PolicyEvaluationResult,
)
from nudisetu.schemas.enums import ScreeningStatusEnum


def calculate_foir(
    existing_monthly_emis: Decimal,
    proposed_monthly_emi: Decimal,
    net_monthly_salary: Decimal,
) -> Optional[Decimal]:
    """Calculate Fixed Obligation to Income Ratio (FOIR %).

    Formula:
    FOIR (%) = ((existing monthly EMIs + proposed monthly EMI) / net monthly salary) * 100

    Guarantees:
    - Zero division avoidance: Returns None if net_monthly_salary is <= 0.
    - Exact Decimal arithmetic with half-up 2 decimal place quantization.
    """
    if net_monthly_salary <= Decimal("0.00"):
        return None

    total_obligations = existing_monthly_emis + proposed_monthly_emi
    raw_foir = (total_obligations / net_monthly_salary) * Decimal("100.00")
    return raw_foir.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_available_emi(
    net_monthly_salary: Decimal,
    existing_monthly_emis: Decimal,
) -> Tuple[Decimal, Decimal]:
    """Calculate Available EMI Capacity and return (available_emi, applicable_ceiling).

    FOIR Ceilings:
    - Salary < ₹35,000.00: 60% (0.60)
    - Salary >= ₹35,000.00: 70% (0.70)

    Formula:
    Available EMI = (net monthly salary * applicable FOIR ceiling) - existing monthly EMIs

    Guarantees:
    - Exact boundary comparison at ₹35,000.00.
    - Preserves negative capacity if existing debts exceed ceiling.
    """
    if net_monthly_salary < PERSONAL_SALARY_FOIR_TIER_THRESHOLD:
        ceiling = PERSONAL_FOIR_CEILING_TIER1
    else:
        ceiling = PERSONAL_FOIR_CEILING_TIER2

    max_permitted_obligations = (net_monthly_salary * ceiling).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    available_emi = (max_permitted_obligations - existing_monthly_emis).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return available_emi, ceiling


def generate_personal_loan_documents(
    net_monthly_salary: Optional[Decimal],
) -> PolicyChecklistResult:
    """Generate deterministic document checklist based on salary boundary.

    Salary Document Threshold: ₹20,000.00 (independent of ₹35,000 FOIR threshold).
    - Salary < ₹20,000: Aadhaar, PAN.
    - Salary >= ₹20,000: Salary slips (3m), Bank statements (3m), Aadhaar, PAN.
    - Optional (all): Gas bill, Rental agreement.
    """
    optional_docs = [
        DocumentRequirement(
            document_code="doc_gas_bill",
            document_name="Recent Gas Utility Bill",
            is_mandatory=False,
            category="address",
        ),
        DocumentRequirement(
            document_code="doc_rental_agreement",
            document_name="Registered Rental Agreement",
            is_mandatory=False,
            category="address",
        ),
    ]

    # Baseline KYC documents mandatory for all applicants
    kyc_docs = [
        DocumentRequirement(
            document_code="doc_aadhaar",
            document_name="Aadhaar Card (Identity & Address Proof)",
            is_mandatory=True,
            category="identity",
        ),
        DocumentRequirement(
            document_code="doc_pan",
            document_name="PAN Card (Permanent Account Number)",
            is_mandatory=True,
            category="identity",
        ),
    ]

    if net_monthly_salary is not None and net_monthly_salary >= PERSONAL_SALARY_DOC_THRESHOLD:
        income_docs = [
            DocumentRequirement(
                document_code="doc_salary_slips_3m",
                document_name="Last 3 Months' Official Salary Slips",
                is_mandatory=True,
                category="income",
            ),
            DocumentRequirement(
                document_code="doc_bank_statements_3m",
                document_name="Last 3 Months' Salary Account Bank Statements",
                is_mandatory=True,
                category="income",
            ),
        ]
        mandatory_docs = income_docs + kyc_docs
    else:
        # Salary < ₹20,000 or salary not yet declared
        mandatory_docs = kyc_docs

    return PolicyChecklistResult(
        mandatory_documents=mandatory_docs,
        optional_documents=optional_docs,
    )


def evaluate_personal_loan(
    input_data: PersonalLoanPolicyInput,
) -> PolicyEvaluationResult:
    """Execute complete deterministic preliminary qualification screening for Personal Loans."""
    evaluated_at = datetime.datetime.now(datetime.timezone.utc)
    missing_fields = []
    review_flags = [FLAG_INDICATIVE_GUIDANCE_ONLY]
    rejection_reasons = []
    rule_outcomes = {}

    # 1. Validate Net Monthly Salary Presence
    if input_data.net_monthly_salary is None or input_data.net_monthly_salary <= Decimal("0.00"):
        missing_fields.append("net_monthly_salary")
        checklist = generate_personal_loan_documents(None)
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type="personal",
            screening_status=ScreeningStatusEnum.NEEDS_MORE_INFO,
            declared_income=input_data.net_monthly_salary,
            declared_existing_emis=input_data.existing_monthly_emis,
            requested_loan_amount=input_data.requested_amount,
            checklist=checklist,
            missing_fields=missing_fields,
            rejection_reasons=["Net monthly salary is missing or zero, preventing eligibility calculation."],
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )

    salary = input_data.net_monthly_salary
    existing_emis = input_data.existing_monthly_emis

    # 2. Compute Available EMI Capacity and Applicable FOIR Ceiling
    available_emi, ceiling = calculate_available_emi(salary, existing_emis)
    max_permitted_foir_pct = (ceiling * Decimal("100.00")).quantize(Decimal("0.01"))

    rule_outcomes["foir_ceiling_percentage"] = str(max_permitted_foir_pct)
    rule_outcomes["salary_band"] = "tier_2_high" if salary >= PERSONAL_SALARY_FOIR_TIER_THRESHOLD else "tier_1_low"

    # Flag negative capacity
    if available_emi < Decimal("0.00"):
        review_flags.append(FLAG_NEGATIVE_AVAILABLE_EMI)

    # 3. Determine Indicative Tenure Guidance
    if salary < PERSONAL_SALARY_FOIR_TIER_THRESHOLD:
        tenure_min = PERSONAL_TENURE_MONTHS_MIN_TIER1
        tenure_max = PERSONAL_TENURE_MONTHS_MAX_TIER1
    else:
        tenure_min = PERSONAL_TENURE_MONTHS_TIER2
        tenure_max = PERSONAL_TENURE_MONTHS_TIER2

    # 4. Generate Document Checklist
    checklist = generate_personal_loan_documents(salary)

    # 5. Evaluate Proposed EMI & FOIR
    calculated_foir = None
    if input_data.proposed_monthly_emi is not None:
        proposed_emi = input_data.proposed_monthly_emi
        calculated_foir = calculate_foir(existing_emis, proposed_emi, salary)
        rule_outcomes["calculated_foir_percentage"] = str(calculated_foir)

        if calculated_foir is not None and calculated_foir <= max_permitted_foir_pct:
            screening_status = ScreeningStatusEnum.QUALIFIED
            rule_outcomes["foir_check"] = "passed"
        else:
            screening_status = ScreeningStatusEnum.NOT_QUALIFIED
            rule_outcomes["foir_check"] = "failed"
            rejection_reasons.append(
                f"Calculated FOIR of {calculated_foir}% exceeds maximum allowable screening ceiling of {max_permitted_foir_pct}%."
            )
    else:
        # Proposed EMI not provided: Screen against Available EMI Capacity
        review_flags.append(FLAG_MISSING_PROPOSED_EMI)
        if available_emi > Decimal("0.00"):
            screening_status = ScreeningStatusEnum.QUALIFIED
            rule_outcomes["capacity_check"] = "passed"
        else:
            screening_status = ScreeningStatusEnum.NOT_QUALIFIED
            rule_outcomes["capacity_check"] = "failed"
            rejection_reasons.append(
                f"Existing monthly EMI obligations (₹{existing_emis}) equal or exceed maximum allowable capacity (₹{salary * ceiling})."
            )

    return PolicyEvaluationResult(
        policy_name=POLICY_NAME,
        policy_version=POLICY_VERSION,
        loan_type="personal",
        screening_status=screening_status,
        calculated_foir_percentage=calculated_foir,
        available_emi_capacity=available_emi,
        declared_income=salary,
        declared_existing_emis=existing_emis,
        requested_loan_amount=input_data.requested_amount,
        indicative_tenure_months_min=tenure_min,
        indicative_tenure_months_max=tenure_max,
        indicative_interest_rate_guidance=PERSONAL_LOAN_INDICATIVE_INTEREST_RATE,
        checklist=checklist,
        rule_outcomes=rule_outcomes,
        review_flags=review_flags,
        missing_fields=missing_fields,
        rejection_reasons=rejection_reasons,
        disclaimer=STANDARD_POLICY_DISCLAIMER,
        evaluated_at=evaluated_at,
    )
