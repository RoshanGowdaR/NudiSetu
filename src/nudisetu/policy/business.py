"""Deterministic MSME Business Loan policy engine and qualification evaluator.

CODE DECIDES. LLM SPEAKS.
All turnover thresholds, calendar-aware anniversary comparisons, ADB benchmarks,
and document requirements are computed deterministically using Python Decimal.
"""

import datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, Tuple

from nudisetu.policy.constants import (
    BUSINESS_ADB_BENCHMARK,
    BUSINESS_LOAN_MAX_TIER1,
    BUSINESS_LOAN_MAX_TIER2,
    BUSINESS_LOAN_MIN_TIER1,
    BUSINESS_LOAN_MIN_TIER2,
    BUSINESS_SALES_TURNOVER_THRESHOLD,
    BUSINESS_VINTAGE_YEARS_TIER1,
    BUSINESS_VINTAGE_YEARS_TIER2,
    FLAG_BUSINESS_BALANCE_CONFIRMATION,
    FLAG_INDICATIVE_GUIDANCE_ONLY,
    POLICY_NAME,
    POLICY_VERSION,
    STANDARD_POLICY_DISCLAIMER,
)
from nudisetu.policy.schemas import (
    BusinessLoanPolicyInput,
    DocumentRequirement,
    PolicyChecklistResult,
    PolicyEvaluationResult,
)
from nudisetu.schemas.enums import ScreeningStatusEnum


FOOD_BUSINESS_CATEGORIES = {
    "hotel",
    "restaurant",
    "hotel_restaurant",
    "food_and_beverage",
    "bakery",
    "food_processing",
    "caterer",
    "cafe",
}


def get_calendar_anniversary(registration_date: datetime.date, years: int) -> datetime.date:
    """Calculate exact Gregorian calendar anniversary date for a given number of years.

    Anniversary Policy for February 29 in non-leap years:
    A registration on February 29 in a leap year reaches its exact calendar anniversary
    on March 1 in non-leap years (representing the full completion of the 365-day annual cycle).
    """
    try:
        return registration_date.replace(year=registration_date.year + years)
    except ValueError:
        # February 29 evaluated in a non-leap year falls back to March 1
        return datetime.date(registration_date.year + years, 3, 1)


def is_vintage_strictly_greater(
    required_years: int,
    registration_date: Optional[datetime.date] = None,
    evaluation_date: Optional[datetime.date] = None,
    vintage_months: Optional[int] = None,
) -> Tuple[bool, Optional[Decimal]]:
    """Determine if business registration vintage is strictly greater than required years.

    Requirements:
    - Compare registration date against exact 1-year or 3-year calendar anniversary.
    - Strictly greater than the threshold: evaluation_date > anniversary.
    - Exactly on the anniversary: returns False (does not qualify).
    - One day before the anniversary: returns False (does not qualify).
    - One day after the anniversary: returns True (qualifies).
    - Future registration dates: returns (False, None).
    - Returns: (meets_requirement: bool, display_vintage_years: Optional[Decimal]).
    """
    if registration_date is not None:
        eval_dt = evaluation_date or datetime.date.today()
        if registration_date > eval_dt:
            # Future registration date is invalid
            return False, None

        anniversary = get_calendar_anniversary(registration_date, required_years)
        meets_requirement = eval_dt > anniversary

        # Calculate exact completed years and days for display/storage
        raw_years = eval_dt.year - registration_date.year
        if (eval_dt.month, eval_dt.day) < (registration_date.month, registration_date.day):
            raw_years -= 1

        last_completed_anniversary = get_calendar_anniversary(registration_date, max(0, raw_years))
        days_in_current_cycle = (eval_dt - last_completed_anniversary).days
        fraction = Decimal(days_in_current_cycle) / Decimal("365.25")
        display_years = (Decimal(raw_years) + fraction).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return meets_requirement, display_years

    if vintage_months is not None:
        if vintage_months < 0:
            return False, None
        required_months = required_years * 12
        meets_requirement = vintage_months > required_months
        display_years = (Decimal(vintage_months) / Decimal("12.0")).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return meets_requirement, display_years

    return False, None


def calculate_registration_vintage_years(
    registration_date: Optional[datetime.date] = None,
    evaluation_date: Optional[datetime.date] = None,
    vintage_months: Optional[int] = None,
) -> Optional[Decimal]:
    """Helper returning display vintage years in Decimal."""
    _, display_years = is_vintage_strictly_greater(
        required_years=1,
        registration_date=registration_date,
        evaluation_date=evaluation_date,
        vintage_months=vintage_months,
    )
    return display_years


def generate_business_loan_documents(
    business_type: str,
) -> PolicyChecklistResult:
    """Generate deterministic document checklist for MSME business loans.

    Food licence (FSSAI) is included ONLY for food & hospitality businesses.
    """
    mandatory_docs = [
        DocumentRequirement(
            document_code="doc_business_reg_proof",
            document_name="Proof of Business Registration (GST, Shop & Establishment, or BBMP Trade Licence)",
            is_mandatory=True,
            category="business",
        ),
        DocumentRequirement(
            document_code="doc_udyam_reg",
            document_name="Udyam MSME Registration Certificate",
            is_mandatory=True,
            category="business",
        ),
        DocumentRequirement(
            document_code="doc_business_bank_statements_12m",
            document_name="Last 12 Months' Official Bank Statements of Primary Business Account",
            is_mandatory=True,
            category="income",
        ),
        DocumentRequirement(
            document_code="doc_aadhaar",
            document_name="Aadhaar Card of Primary Proprietor/Promoter",
            is_mandatory=True,
            category="identity",
        ),
        DocumentRequirement(
            document_code="doc_pan",
            document_name="PAN Card of Primary Proprietor/Promoter and Entity",
            is_mandatory=True,
            category="identity",
        ),
    ]

    # Conditional FSSAI Food Licence
    normalized_type = business_type.strip().lower().replace(" ", "_")
    if normalized_type in FOOD_BUSINESS_CATEGORIES:
        mandatory_docs.append(
            DocumentRequirement(
                document_code="doc_fssai_licence",
                document_name="FSSAI Food Licence (Mandatory for Food & Beverage Establishments)",
                is_mandatory=True,
                category="business",
            )
        )

    optional_docs = [
        DocumentRequirement(
            document_code="doc_itr_acknowledgement_2y",
            document_name="Last 2 Years' Income Tax Return (ITR) Acknowledgements and Financials",
            is_mandatory=False,
            category="income",
        ),
    ]

    return PolicyChecklistResult(
        mandatory_documents=mandatory_docs,
        optional_documents=optional_docs,
    )


def evaluate_business_loan(
    input_data: BusinessLoanPolicyInput,
) -> PolicyEvaluationResult:
    """Execute complete deterministic preliminary qualification screening for MSME Business Loans."""
    evaluated_at = datetime.datetime.now(datetime.timezone.utc)
    missing_fields = []
    review_flags = [FLAG_INDICATIVE_GUIDANCE_ONLY]
    rejection_reasons = []
    rule_outcomes = {}

    checklist = generate_business_loan_documents(input_data.business_type)

    # 1. Validate Monthly Sales Turnover Presence
    if input_data.monthly_sales is None or input_data.monthly_sales <= Decimal("0.00"):
        missing_fields.append("monthly_sales")
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type="business",
            screening_status=ScreeningStatusEnum.NEEDS_MORE_INFO,
            declared_income=input_data.monthly_sales,
            requested_loan_amount=input_data.requested_amount,
            checklist=checklist,
            missing_fields=missing_fields,
            rejection_reasons=["Monthly sales turnover is missing or zero, preventing tier classification."],
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )

    sales = input_data.monthly_sales

    # 2. Determine Sales Band & Screening Parameters
    is_high_sales = sales >= BUSINESS_SALES_TURNOVER_THRESHOLD
    rule_outcomes["sales_band"] = "high_sales_tier2" if is_high_sales else "lower_sales_tier1"

    if is_high_sales:
        required_vintage_years = 3
        envelope_min = BUSINESS_LOAN_MIN_TIER2  # 10 Lakh
        envelope_max = BUSINESS_LOAN_MAX_TIER2  # 20 Lakh
    else:
        required_vintage_years = 1
        envelope_min = BUSINESS_LOAN_MIN_TIER1  # 5 Lakh
        envelope_max = BUSINESS_LOAN_MAX_TIER1  # 10 Lakh
        # Lower sales band ADB is approximate and requires lender confirmation
        review_flags.append(FLAG_BUSINESS_BALANCE_CONFIRMATION)

    # 3. Evaluate Exact Calendar Registration Vintage
    meets_vintage, vintage_years = is_vintage_strictly_greater(
        required_years=required_vintage_years,
        registration_date=input_data.registration_date,
        evaluation_date=input_data.evaluation_date,
        vintage_months=input_data.registration_vintage_months,
    )

    if vintage_years is None:
        if input_data.registration_date and input_data.evaluation_date and input_data.registration_date > input_data.evaluation_date:
            missing_fields.append("registration_date")
            rejection_reasons.append("Business registration date is in the future relative to evaluation date.")
            return PolicyEvaluationResult(
                policy_name=POLICY_NAME,
                policy_version=POLICY_VERSION,
                loan_type="business",
                screening_status=ScreeningStatusEnum.NEEDS_MORE_INFO,
                declared_income=sales,
                requested_loan_amount=input_data.requested_amount,
                checklist=checklist,
                missing_fields=missing_fields,
                rejection_reasons=rejection_reasons,
                disclaimer=STANDARD_POLICY_DISCLAIMER,
                evaluated_at=evaluated_at,
            )

        missing_fields.append("registration_vintage")
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type="business",
            screening_status=ScreeningStatusEnum.NEEDS_MORE_INFO,
            declared_income=sales,
            requested_loan_amount=input_data.requested_amount,
            checklist=checklist,
            missing_fields=missing_fields,
            rejection_reasons=["Business registration date or vintage in months is required."],
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )

    rule_outcomes["business_vintage_years"] = str(vintage_years)

    # 4. Check Exact Vintage Boundary (Must be strictly greater than anniversary)
    if not meets_vintage:
        rejection_reasons.append(
            f"Business registration vintage ({vintage_years} years) does not satisfy the requirement of strictly "
            f"greater than {required_vintage_years} year(s) on the evaluation date."
        )
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type="business",
            screening_status=ScreeningStatusEnum.NOT_QUALIFIED,
            business_vintage_years=vintage_years,
            average_daily_balance=input_data.average_daily_balance,
            declared_income=sales,
            requested_loan_amount=input_data.requested_amount,
            indicative_loan_envelope_min=envelope_min,
            indicative_loan_envelope_max=envelope_max,
            checklist=checklist,
            rule_outcomes=rule_outcomes,
            review_flags=review_flags,
            missing_fields=missing_fields,
            rejection_reasons=rejection_reasons,
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )

    # 5. Check Average Daily Balance (ADB)
    adb = input_data.average_daily_balance
    if adb is None:
        missing_fields.append("average_daily_balance")
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type="business",
            screening_status=ScreeningStatusEnum.NEEDS_MORE_INFO,
            business_vintage_years=vintage_years,
            declared_income=sales,
            requested_loan_amount=input_data.requested_amount,
            indicative_loan_envelope_min=envelope_min,
            indicative_loan_envelope_max=envelope_max,
            checklist=checklist,
            rule_outcomes=rule_outcomes,
            review_flags=review_flags,
            missing_fields=missing_fields,
            rejection_reasons=["Average daily bank balance (ADB) is required to complete screening."],
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )

    rule_outcomes["average_daily_balance"] = str(adb)

    if is_high_sales:
        # High sales band requires hard ADB > ₹70,000
        if adb > BUSINESS_ADB_BENCHMARK:
            screening_status = ScreeningStatusEnum.QUALIFIED
            rule_outcomes["adb_check"] = "passed"
        else:
            screening_status = ScreeningStatusEnum.NOT_QUALIFIED
            rule_outcomes["adb_check"] = "failed"
            rejection_reasons.append(
                f"Average daily balance of ₹{adb} does not satisfy the required threshold of > ₹{BUSINESS_ADB_BENCHMARK} for high-sales MSME loans."
            )
    else:
        # Lower sales band: ADB ~70,000 is approximate.
        # DO NOT turn into unconditional hard rejection; route to manual review!
        if adb >= BUSINESS_ADB_BENCHMARK:
            screening_status = ScreeningStatusEnum.QUALIFIED
            rule_outcomes["adb_check"] = "passed_indicative"
            rule_outcomes["adb_note"] = (
                f"ADB of ₹{adb} satisfies the tentative benchmark of ₹{BUSINESS_ADB_BENCHMARK}; "
                "final threshold is subject to partner lender confirmation."
            )
        else:
            screening_status = ScreeningStatusEnum.MANUAL_REVIEW
            rule_outcomes["adb_check"] = "below_indicative_benchmark_routed_to_manual_review"
            rule_outcomes["manual_review_reason"] = (
                f"Average daily balance of ₹{adb} is below the indicative ₹70,000 benchmark for monthly sales under ₹10 Lakh. "
                "Because this threshold is tentative and pending lender confirmation, this application is routed for "
                "partner lender review rather than rejected."
            )

    return PolicyEvaluationResult(
        policy_name=POLICY_NAME,
        policy_version=POLICY_VERSION,
        loan_type="business",
        screening_status=screening_status,
        business_vintage_years=vintage_years,
        average_daily_balance=adb,
        declared_income=sales,
        requested_loan_amount=input_data.requested_amount,
        indicative_loan_envelope_min=envelope_min,
        indicative_loan_envelope_max=envelope_max,
        checklist=checklist,
        rule_outcomes=rule_outcomes,
        review_flags=review_flags,
        missing_fields=missing_fields,
        rejection_reasons=rejection_reasons,
        disclaimer=STANDARD_POLICY_DISCLAIMER,
        evaluated_at=evaluated_at,
    )
