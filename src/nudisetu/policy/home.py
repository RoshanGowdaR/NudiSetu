"""Deterministic Residential Home Loan policy engine and qualification evaluator.

CODE DECIDES. LLM SPEAKS.
All LTV calculations, property document checklists, and income bifurcation requirements
are computed deterministically using Python Decimal.
"""

import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional

from nudisetu.policy.constants import (
    FLAG_INDICATIVE_GUIDANCE_ONLY,
    FLAG_INDICATIVE_LTV_EXCEEDED,
    HOME_LOAN_INDICATIVE_INTEREST_RATE,
    HOME_LOAN_INDICATIVE_LTV_RATIO,
    HOME_LOAN_INDICATIVE_TENURE_MONTHS,
    POLICY_NAME,
    POLICY_VERSION,
    STANDARD_POLICY_DISCLAIMER,
)
from nudisetu.policy.schemas import (
    DocumentRequirement,
    HomeLoanPolicyInput,
    PolicyChecklistResult,
    PolicyEvaluationResult,
)
from nudisetu.schemas.enums import ScreeningStatusEnum


def calculate_indicative_ltv(
    property_value: Decimal,
) -> Decimal:
    """Calculate Indicative Loan-to-Value (LTV) max amount based on 80% benchmark.

    Formula:
    Indicative LTV Amount = property_value * 0.80

    Guarantees:
    - Pure Decimal arithmetic quantized to 2 decimal places.
    - Clear distinction as indicative guidance rather than bank commitment.
    """
    if property_value <= Decimal("0.00"):
        return Decimal("0.00")
    return (property_value * HOME_LOAN_INDICATIVE_LTV_RATIO).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def generate_home_loan_documents(
    applicant_income_type: str,
    has_building_plan: bool = False,
) -> PolicyChecklistResult:
    """Generate deterministic document checklist for residential home loans.

    Includes comprehensive property title verification documents plus
    bifurcated income documentation for salaried vs self-employed applicants.
    """
    property_mandatory_docs = [
        DocumentRequirement(
            document_code="doc_khata_certificate",
            document_name="E-Khata or valid Khata Certificate & Extract (A-Khata / municipal record)",
            is_mandatory=True,
            category="property",
        ),
        DocumentRequirement(
            document_code="doc_mother_deed",
            document_name="Mother Deed (establishing continuous root of title)",
            is_mandatory=True,
            category="property",
        ),
        DocumentRequirement(
            document_code="doc_sale_deeds",
            document_name="Registered Sale Deeds tracing ownership sequence",
            is_mandatory=True,
            category="property",
        ),
        DocumentRequirement(
            document_code="doc_encumbrance_certificate_2004_present",
            document_name="Encumbrance Certificate (EC) spanning 2004 to present date (Form 15)",
            is_mandatory=True,
            category="property",
        ),
        DocumentRequirement(
            document_code="doc_property_tax_receipt",
            document_name="Latest Property Tax Paid Receipt with active municipal assessment number",
            is_mandatory=True,
            category="property",
        ),
    ]

    optional_property_docs = []
    if has_building_plan:
        property_mandatory_docs.append(
            DocumentRequirement(
                document_code="doc_sanctioned_building_plan",
                document_name="Sanctioned / Municipal Building-Approved Plan",
                is_mandatory=True,
                category="property",
            )
        )
    else:
        optional_property_docs.append(
            DocumentRequirement(
                document_code="doc_sanctioned_building_plan",
                document_name="Sanctioned / Municipal Building-Approved Plan (if construction/unit completed)",
                is_mandatory=False,
                category="property",
            )
        )

    # Income Document Bifurcation
    normalized_income_type = applicant_income_type.strip().lower()
    if normalized_income_type == "self_employed":
        income_docs = [
            DocumentRequirement(
                document_code="doc_business_reg_proof",
                document_name="Proof of Business Registration (GST, Shop & Establishment, or Udyam)",
                is_mandatory=True,
                category="income",
            ),
            DocumentRequirement(
                document_code="doc_business_bank_statements_12m",
                document_name="Last 12 Months' Bank Statements of Primary Business/Operative Account",
                is_mandatory=True,
                category="income",
            ),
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
        optional_income_docs = [
            DocumentRequirement(
                document_code="doc_itr_acknowledgement_2y",
                document_name="Last 2-3 Years' Income Tax Returns (ITR) and Computation of Income",
                is_mandatory=False,
                category="income",
            )
        ]
    else:
        # Default: Salaried applicant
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
        optional_income_docs = [
            DocumentRequirement(
                document_code="doc_form_16",
                document_name="Form 16 / Part B for the latest financial year",
                is_mandatory=False,
                category="income",
            )
        ]

    return PolicyChecklistResult(
        mandatory_documents=property_mandatory_docs + income_docs,
        optional_documents=optional_property_docs + optional_income_docs,
    )


def evaluate_home_loan(
    input_data: HomeLoanPolicyInput,
) -> PolicyEvaluationResult:
    """Execute complete deterministic preliminary qualification screening for Residential Home Loans."""
    evaluated_at = datetime.datetime.now(datetime.timezone.utc)
    missing_fields = []
    review_flags = [FLAG_INDICATIVE_GUIDANCE_ONLY]
    rejection_reasons = []
    rule_outcomes = {}

    checklist = generate_home_loan_documents(
        applicant_income_type=input_data.applicant_income_type,
        has_building_plan=input_data.has_building_plan,
    )

    # 1. Validate Property Value Presence
    if input_data.property_value is None or input_data.property_value <= Decimal("0.00"):
        missing_fields.append("property_value")
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type="home",
            screening_status=ScreeningStatusEnum.NEEDS_MORE_INFO,
            declared_income=input_data.monthly_income,
            declared_existing_emis=input_data.existing_monthly_emis,
            requested_loan_amount=input_data.requested_amount,
            checklist=checklist,
            missing_fields=missing_fields,
            rejection_reasons=["Property value is required to calculate indicative 80% LTV envelope."],
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )

    prop_value = input_data.property_value
    max_indicative_ltv_amount = calculate_indicative_ltv(prop_value)
    indicative_ltv_pct = Decimal("80.00")

    rule_outcomes["property_value"] = str(prop_value)
    rule_outcomes["indicative_ltv_percentage"] = str(indicative_ltv_pct)
    rule_outcomes["max_indicative_ltv_amount"] = str(max_indicative_ltv_amount)

    # 2. Evaluate Requested Loan Amount vs Indicative 80% LTV Reference
    if input_data.requested_amount is not None:
        req_amount = input_data.requested_amount
        if req_amount > max_indicative_ltv_amount:
            # 80% LTV is indicative guidance, not an unconditional hard rejection
            screening_status = ScreeningStatusEnum.MANUAL_REVIEW
            review_flags.append(FLAG_INDICATIVE_LTV_EXCEEDED)
            rule_outcomes["ltv_check"] = "exceeds_indicative_benchmark_routed_to_manual_review"
            rule_outcomes["manual_review_reason"] = (
                f"Requested loan amount of ₹{req_amount} exceeds the indicative 80% LTV reference "
                f"of ₹{max_indicative_ltv_amount} (based on property valuation of ₹{prop_value}). "
                "Because 80% LTV is indicative guidance rather than a universal lender hard ceiling, "
                "this application is routed for partner lender review."
            )
        else:
            screening_status = ScreeningStatusEnum.QUALIFIED
            rule_outcomes["ltv_check"] = "within_indicative_benchmark"
    else:
        # No specific amount requested yet: Qualified for indicative envelope
        screening_status = ScreeningStatusEnum.QUALIFIED
        rule_outcomes["ltv_check"] = "indicative_envelope_provided"

    return PolicyEvaluationResult(
        policy_name=POLICY_NAME,
        policy_version=POLICY_VERSION,
        loan_type="home",
        screening_status=screening_status,
        indicative_ltv_percentage=indicative_ltv_pct,
        declared_income=input_data.monthly_income,
        declared_existing_emis=input_data.existing_monthly_emis,
        requested_loan_amount=input_data.requested_amount,
        indicative_loan_envelope_min=Decimal("100000.00"),
        indicative_loan_envelope_max=max_indicative_ltv_amount,
        indicative_tenure_months_min=HOME_LOAN_INDICATIVE_TENURE_MONTHS,
        indicative_tenure_months_max=HOME_LOAN_INDICATIVE_TENURE_MONTHS,
        indicative_interest_rate_guidance=HOME_LOAN_INDICATIVE_INTEREST_RATE,
        checklist=checklist,
        rule_outcomes=rule_outcomes,
        review_flags=review_flags,
        missing_fields=missing_fields,
        rejection_reasons=rejection_reasons,
        disclaimer=STANDARD_POLICY_DISCLAIMER,
        evaluated_at=evaluated_at,
    )
