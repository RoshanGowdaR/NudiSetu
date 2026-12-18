"""Comprehensive unit tests for NudiSetu deterministic lending policy engine.

CODE DECIDES. LLM SPEAKS.
Validates all mathematical formulas, salary/sales boundaries, document checklists,
vintage calculations, and screening state classifications using exact Python Decimals.
"""

import datetime
from decimal import Decimal
import pytest
from pydantic import ValidationError

from nudisetu.policy.business import (
    calculate_registration_vintage_years,
    generate_business_loan_documents,
    get_calendar_anniversary,
    is_vintage_strictly_greater,
    evaluate_business_loan,
)
from nudisetu.policy.constants import (
    BUSINESS_ADB_BENCHMARK,
    FLAG_BUSINESS_BALANCE_CONFIRMATION,
    FLAG_INDICATIVE_GUIDANCE_ONLY,
    FLAG_INDICATIVE_LTV_EXCEEDED,
    FLAG_MISSING_PROPOSED_EMI,
    FLAG_NEGATIVE_AVAILABLE_EMI,
    HOME_LOAN_INDICATIVE_INTEREST_RATE,
    HOME_LOAN_INDICATIVE_LTV_RATIO,
    PERSONAL_FOIR_CEILING_TIER1,
    PERSONAL_FOIR_CEILING_TIER2,
    PERSONAL_LOAN_INDICATIVE_INTEREST_RATE,
    POLICY_NAME,
    POLICY_VERSION,
    STANDARD_POLICY_DISCLAIMER,
)
from nudisetu.policy.engine import evaluate_loan_policy
from nudisetu.policy.home import (
    calculate_indicative_ltv,
    generate_home_loan_documents,
    evaluate_home_loan,
)
from nudisetu.policy.personal import (
    calculate_available_emi,
    calculate_foir,
    generate_personal_loan_documents,
    evaluate_personal_loan,
)
from nudisetu.policy.schemas import (
    BusinessLoanPolicyInput,
    HomeLoanPolicyInput,
    PersonalLoanPolicyInput,
)
from nudisetu.schemas.enums import ScreeningStatusEnum


# ===========================================================================
# 1. Personal Loan Tests
# ===========================================================================

class TestPersonalLoanCalculations:
    """Validate FOIR and Available EMI arithmetic."""

    def test_foir_formula_exact_arithmetic(self):
        # Salary 50,000, Existing EMIs 10,000, Proposed EMI 15,000 -> FOIR = 25,000 / 50,000 = 50.00%
        foir = calculate_foir(
            existing_monthly_emis=Decimal("10000.00"),
            proposed_monthly_emi=Decimal("15000.00"),
            net_monthly_salary=Decimal("50000.00"),
        )
        assert foir == Decimal("50.00")
        assert isinstance(foir, Decimal)

    def test_foir_avoids_division_by_zero(self):
        assert calculate_foir(Decimal("5000.00"), Decimal("5000.00"), Decimal("0.00")) is None
        assert calculate_foir(Decimal("5000.00"), Decimal("5000.00"), Decimal("-1000.00")) is None

    def test_available_emi_salary_boundaries(self):
        # Boundary 1: ₹34,999.99 (< 35,000 -> 60% ceiling = 20,999.994 -> 20,999.99)
        avail_below, ceiling_below = calculate_available_emi(
            net_monthly_salary=Decimal("34999.99"),
            existing_monthly_emis=Decimal("0.00"),
        )
        assert ceiling_below == Decimal("0.60")
        assert avail_below == Decimal("20999.99")

        # Boundary 2: ₹35,000.00 (>= 35,000 -> 70% ceiling = 24,500.00)
        avail_exact, ceiling_exact = calculate_available_emi(
            net_monthly_salary=Decimal("35000.00"),
            existing_monthly_emis=Decimal("0.00"),
        )
        assert ceiling_exact == Decimal("0.70")
        assert avail_exact == Decimal("24500.00")

        # Boundary 3: ₹35,000.01 (>= 35,000 -> 70% ceiling = 24,500.01)
        avail_above, ceiling_above = calculate_available_emi(
            net_monthly_salary=Decimal("35000.01"),
            existing_monthly_emis=Decimal("0.00"),
        )
        assert ceiling_above == Decimal("0.70")
        assert avail_above == Decimal("24500.01")

    def test_available_emi_with_existing_obligations(self):
        # Salary 60,000 (70% = 42,000), Existing EMIs 15,000 -> Available = 27,000.00
        avail, _ = calculate_available_emi(
            net_monthly_salary=Decimal("60000.00"),
            existing_monthly_emis=Decimal("15000.00"),
        )
        assert avail == Decimal("27000.00")

    def test_negative_available_emi_preserved(self):
        # Salary 40,000 (70% = 28,000), Existing EMIs 35,000 -> Available = -7,000.00
        avail, _ = calculate_available_emi(
            net_monthly_salary=Decimal("40000.00"),
            existing_monthly_emis=Decimal("35000.00"),
        )
        assert avail == Decimal("-7000.00")

    def test_document_checklist_salary_boundaries(self):
        # Boundary 1: ₹19,999.99 -> KYC only (Aadhaar, PAN)
        docs_below = generate_personal_loan_documents(Decimal("19999.99"))
        codes_below = [d.document_code for d in docs_below.mandatory_documents]
        assert "doc_aadhaar" in codes_below
        assert "doc_pan" in codes_below
        assert "doc_salary_slips_3m" not in codes_below

        # Boundary 2: ₹20,000.00 -> Salary slips (3m), Bank statements (3m), Aadhaar, PAN
        docs_exact = generate_personal_loan_documents(Decimal("20000.00"))
        codes_exact = [d.document_code for d in docs_exact.mandatory_documents]
        assert "doc_salary_slips_3m" in codes_exact
        assert "doc_bank_statements_3m" in codes_exact
        assert "doc_aadhaar" in codes_exact
        assert "doc_pan" in codes_exact

        # Boundary 3: ₹20,000.01 -> Full income documents
        docs_above = generate_personal_loan_documents(Decimal("20000.01"))
        codes_above = [d.document_code for d in docs_above.mandatory_documents]
        assert "doc_salary_slips_3m" in codes_above

    def test_evaluate_personal_loan_qualified(self):
        inp = PersonalLoanPolicyInput(
            net_monthly_salary=Decimal("50000.00"),
            existing_monthly_emis=Decimal("10000.00"),
            proposed_monthly_emi=Decimal("15000.00"),  # FOIR = 25,000 / 50,000 = 50% <= 70%
            requested_amount=Decimal("300000.00"),
        )
        res = evaluate_personal_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.QUALIFIED
        assert res.calculated_foir_percentage == Decimal("50.00")
        assert res.available_emi_capacity == Decimal("25000.00")
        assert res.policy_name == POLICY_NAME
        assert res.policy_version == POLICY_VERSION
        assert res.indicative_interest_rate_guidance == PERSONAL_LOAN_INDICATIVE_INTEREST_RATE
        assert res.indicative_tenure_months_min == 60

    def test_evaluate_personal_loan_not_qualified_exceeds_foir(self):
        inp = PersonalLoanPolicyInput(
            net_monthly_salary=Decimal("40000.00"),
            existing_monthly_emis=Decimal("20000.00"),
            proposed_monthly_emi=Decimal("15000.00"),  # Total = 35,000 / 40,000 = 87.5% > 70%
        )
        res = evaluate_personal_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.NOT_QUALIFIED
        assert res.calculated_foir_percentage == Decimal("87.50")
        assert len(res.rejection_reasons) > 0

    def test_evaluate_personal_loan_missing_income_returns_needs_more_info(self):
        inp = PersonalLoanPolicyInput(net_monthly_salary=None)
        res = evaluate_personal_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.NEEDS_MORE_INFO
        assert "net_monthly_salary" in res.missing_fields

    def test_personal_loan_rejects_negative_salary(self):
        with pytest.raises(ValidationError):
            PersonalLoanPolicyInput(net_monthly_salary=Decimal("-5000.00"))


# ===========================================================================
# 2. Business Loan Tests (Calendar Anniversary & Balance Guidance)
# ===========================================================================

class TestBusinessLoanPolicy:
    """Validate MSME business loan screening, calendar anniversary helper, and balance guidance."""

    def test_calendar_anniversary_helper(self):
        # Normal date: 1 year from 2025-06-15 -> 2026-06-15
        assert get_calendar_anniversary(datetime.date(2025, 6, 15), 1) == datetime.date(2026, 6, 15)
        assert get_calendar_anniversary(datetime.date(2023, 6, 15), 3) == datetime.date(2026, 6, 15)

        # Leap year date: Feb 29, 2024 evaluated in non-leap year 2025 -> March 1, 2025
        assert get_calendar_anniversary(datetime.date(2024, 2, 29), 1) == datetime.date(2025, 3, 1)

        # Leap year date evaluated in leap year: Feb 29, 2024 + 4 years -> Feb 29, 2028
        assert get_calendar_anniversary(datetime.date(2024, 2, 29), 4) == datetime.date(2028, 2, 29)

    def test_vintage_strictly_greater_anniversary_boundaries(self):
        reg_dt = datetime.date(2025, 11, 23)

        # 1. Day before 1-yr anniversary: 2026-11-22 -> DOES NOT QUALIFY
        meets_before, _ = is_vintage_strictly_greater(1, reg_dt, datetime.date(2026, 11, 22))
        assert meets_before is False

        # 2. Exact 1-yr anniversary: 2026-11-23 -> DOES NOT QUALIFY (strictly greater required)
        meets_exact, _ = is_vintage_strictly_greater(1, reg_dt, datetime.date(2026, 11, 23))
        assert meets_exact is False

        # 3. Day after 1-yr anniversary: 2026-11-24 -> QUALIFIES
        meets_after, display_after = is_vintage_strictly_greater(1, reg_dt, datetime.date(2026, 11, 24))
        assert meets_after is True
        assert display_after is not None

        # 4. Exact 3-yr anniversary boundary
        reg_3y = datetime.date(2023, 11, 23)
        # Day before
        assert is_vintage_strictly_greater(3, reg_3y, datetime.date(2026, 11, 22))[0] is False
        # Exact anniversary
        assert is_vintage_strictly_greater(3, reg_3y, datetime.date(2026, 11, 23))[0] is False
        # Day after
        assert is_vintage_strictly_greater(3, reg_3y, datetime.date(2026, 11, 24))[0] is True

    def test_vintage_leap_year_registration_anniversary_in_non_leap_year(self):
        # Registered on leap day: Feb 29, 2024
        reg_leap = datetime.date(2024, 2, 29)
        # In non-leap year 2025, anniversary is March 1, 2025
        # Feb 28, 2025: Day before anniversary -> False
        assert is_vintage_strictly_greater(1, reg_leap, datetime.date(2025, 2, 28))[0] is False
        # March 1, 2025: Exact anniversary -> False (strictly greater required)
        assert is_vintage_strictly_greater(1, reg_leap, datetime.date(2025, 3, 1))[0] is False
        # March 2, 2025: Day after anniversary -> True
        assert is_vintage_strictly_greater(1, reg_leap, datetime.date(2025, 3, 2))[0] is True

    def test_vintage_future_date_rejected(self):
        reg_future = datetime.date(2027, 1, 1)
        eval_dt = datetime.date(2026, 11, 23)
        meets, val = is_vintage_strictly_greater(1, reg_future, eval_dt)
        assert meets is False
        assert val is None

    def test_business_document_checklist_food_licence_condition(self):
        retail_docs = generate_business_loan_documents("retail_trader")
        codes_retail = [d.document_code for d in retail_docs.mandatory_documents]
        assert "doc_fssai_licence" not in codes_retail
        assert "doc_udyam_reg" in codes_retail

        food_docs = generate_business_loan_documents("hotel_restaurant")
        codes_food = [d.document_code for d in food_docs.mandatory_documents]
        assert "doc_fssai_licence" in codes_food

        bakery_docs = generate_business_loan_documents("bakery")
        assert "doc_fssai_licence" in [d.document_code for d in bakery_docs.mandatory_documents]

    def test_high_sales_band_boundary_and_qualification(self):
        eval_dt = datetime.date(2026, 11, 23)
        # Boundary: Sales ₹10 Lakh exactly (>= 10L -> requires vintage > 3 yrs, ADB > 70k)
        inp = BusinessLoanPolicyInput(
            monthly_sales=Decimal("1000000.00"),
            average_daily_balance=Decimal("85000.00"),
            registration_date=datetime.date(2022, 11, 20),  # 4 years > 3 years
            evaluation_date=eval_dt,
        )
        res = evaluate_business_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.QUALIFIED
        assert res.indicative_loan_envelope_min == Decimal("1000000.00")
        assert res.indicative_loan_envelope_max == Decimal("2000000.00")

    def test_high_sales_band_fails_when_vintage_under_or_equal_3_years(self):
        # Registration on 2023-11-23 evaluated on 2026-11-23 is exactly on anniversary (<= 3.0 yrs)
        inp = BusinessLoanPolicyInput(
            monthly_sales=Decimal("1500000.00"),
            average_daily_balance=Decimal("90000.00"),
            registration_date=datetime.date(2023, 11, 23),
            evaluation_date=datetime.date(2026, 11, 23),
        )
        res = evaluate_business_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.NOT_QUALIFIED
        assert "does not satisfy the requirement of strictly greater than 3 year(s)" in res.rejection_reasons[0]

    def test_lower_sales_band_boundary_and_manual_review_on_adb(self):
        # Sales ₹999,999.99 (< 10L -> requires vintage > 1 yr, ADB ~ 70k)
        # ADB < 70,000 must NOT unconditionally reject; routes to MANUAL_REVIEW with flag!
        inp = BusinessLoanPolicyInput(
            monthly_sales=Decimal("999999.99"),
            average_daily_balance=Decimal("45000.00"),  # < 70k
            registration_date=datetime.date(2024, 11, 20),
            evaluation_date=datetime.date(2026, 11, 23),
        )
        res = evaluate_business_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.MANUAL_REVIEW
        assert FLAG_BUSINESS_BALANCE_CONFIRMATION in res.review_flags
        assert res.indicative_loan_envelope_min == Decimal("500000.00")
        assert res.indicative_loan_envelope_max == Decimal("1000000.00")

    def test_lower_sales_band_qualifies_with_adequate_adb_and_preserves_flag(self):
        # ADB >= 70,000 qualifies, but still preserves FLAG_BUSINESS_BALANCE_CONFIRMATION
        inp = BusinessLoanPolicyInput(
            monthly_sales=Decimal("600000.00"),
            average_daily_balance=Decimal("75000.00"),
            registration_date=datetime.date(2025, 5, 10),
            evaluation_date=datetime.date(2026, 11, 23),
        )
        res = evaluate_business_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.QUALIFIED
        assert FLAG_BUSINESS_BALANCE_CONFIRMATION in res.review_flags
        assert "final threshold is subject to partner lender confirmation" in res.rule_outcomes["adb_note"]

    def test_business_missing_sales_returns_needs_more_info(self):
        inp = BusinessLoanPolicyInput(monthly_sales=None)
        res = evaluate_business_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.NEEDS_MORE_INFO
        assert "monthly_sales" in res.missing_fields


# ===========================================================================
# 3. Home Loan Tests (Indicative LTV & Manual Review on Exceeded Benchmark)
# ===========================================================================

class TestHomeLoanPolicy:
    """Validate 80% LTV arithmetic, document checklists, and manual review routing."""

    def test_indicative_ltv_exact_arithmetic(self):
        # Property value ₹1 Crore (10,000,000.00) -> 80% LTV = 8,000,000.00
        ltv = calculate_indicative_ltv(Decimal("10000000.00"))
        assert ltv == Decimal("8000000.00")
        assert isinstance(ltv, Decimal)

    def test_home_loan_exact_80_percent_boundary_qualifies(self):
        # Property value ₹1 Crore, Requested exactly ₹80 Lakh (80.00%) -> QUALIFIED
        inp = HomeLoanPolicyInput(
            property_value=Decimal("10000000.00"),
            requested_amount=Decimal("8000000.00"),
            applicant_income_type="salaried",
            monthly_income=Decimal("200000.00"),
        )
        res = evaluate_home_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.QUALIFIED
        assert res.rule_outcomes["ltv_check"] == "within_indicative_benchmark"
        assert FLAG_INDICATIVE_LTV_EXCEEDED not in res.review_flags

    def test_home_loan_80_point_01_percent_routes_to_manual_review_not_rejected(self):
        # Property value ₹1 Crore, Requested ₹80,01,000 (80.01%) -> MANUAL_REVIEW with flag!
        inp = HomeLoanPolicyInput(
            property_value=Decimal("10000000.00"),
            requested_amount=Decimal("8001000.00"),
            applicant_income_type="salaried",
            monthly_income=Decimal("200000.00"),
        )
        res = evaluate_home_loan(inp)
        # Must NEVER be automatically classified as NOT_QUALIFIED!
        assert res.screening_status == ScreeningStatusEnum.MANUAL_REVIEW
        assert res.screening_status != ScreeningStatusEnum.NOT_QUALIFIED
        assert FLAG_INDICATIVE_LTV_EXCEEDED in res.review_flags
        assert "indicative guidance rather than a universal lender hard ceiling" in res.rule_outcomes["manual_review_reason"]

    def test_home_loan_84_percent_routes_to_manual_review_not_rejected(self):
        # Property value ₹1 Crore, Requested ₹84 Lakh (84.00%) -> MANUAL_REVIEW with flag
        inp = HomeLoanPolicyInput(
            property_value=Decimal("10000000.00"),
            requested_amount=Decimal("8400000.00"),
            applicant_income_type="salaried",
            monthly_income=Decimal("200000.00"),
        )
        res = evaluate_home_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.MANUAL_REVIEW
        assert res.screening_status != ScreeningStatusEnum.NOT_QUALIFIED
        assert FLAG_INDICATIVE_LTV_EXCEEDED in res.review_flags

    def test_home_loan_missing_property_value_returns_needs_more_info(self):
        inp = HomeLoanPolicyInput(property_value=None)
        res = evaluate_home_loan(inp)
        assert res.screening_status == ScreeningStatusEnum.NEEDS_MORE_INFO
        assert "property_value" in res.missing_fields

    def test_home_loan_rejects_negative_property_value(self):
        with pytest.raises(ValidationError):
            HomeLoanPolicyInput(property_value=Decimal("-1000000.00"))

    def test_home_loan_cannot_promise_80_percent_funding(self):
        inp = HomeLoanPolicyInput(
            property_value=Decimal("5000000.00"),
        )
        res = evaluate_home_loan(inp)
        assert FLAG_INDICATIVE_GUIDANCE_ONLY in res.review_flags
        assert "indicative guidance only" in res.disclaimer
        assert "do not constitute an official credit quote" in res.disclaimer

    def test_home_loan_document_checklist_bifurcation(self):
        salaried_docs = generate_home_loan_documents(applicant_income_type="salaried")
        salaried_codes = [d.document_code for d in salaried_docs.mandatory_documents]
        assert "doc_khata_certificate" in salaried_codes
        assert "doc_mother_deed" in salaried_codes
        assert "doc_encumbrance_certificate_2004_present" in salaried_codes
        assert "doc_salary_slips_3m" in salaried_codes
        assert "doc_business_reg_proof" not in salaried_codes

        self_employed_docs = generate_home_loan_documents(applicant_income_type="self_employed")
        se_codes = [d.document_code for d in self_employed_docs.mandatory_documents]
        assert "doc_khata_certificate" in se_codes
        assert "doc_business_reg_proof" in se_codes
        assert "doc_business_bank_statements_12m" in se_codes
        assert "doc_salary_slips_3m" not in se_codes


# ===========================================================================
# 4. Unified Dispatcher & Safety Guarantees
# ===========================================================================

class TestUnifiedEngineAndSafety:
    """Validate product routing, unsupported product handling, and absence of bank-approved states."""

    def test_unsupported_product_routing(self):
        res = evaluate_loan_policy(loan_type="gold_loan", payload={})
        assert res.screening_status == ScreeningStatusEnum.UNSUPPORTED
        assert "outside the supported lending catalog" in res.rejection_reasons[0]

        res_vehicle = evaluate_loan_policy(loan_type="vehicle_loan", payload={})
        assert res_vehicle.screening_status == ScreeningStatusEnum.UNSUPPORTED

    def test_strictly_no_bank_approved_status_invented(self):
        all_statuses = {s.value for s in ScreeningStatusEnum}
        forbidden_states = {"approved", "bank_approved", "guaranteed", "sanctioned"}
        for f in forbidden_states:
            assert f not in all_statuses

    def test_zero_float_calculations_in_results(self):
        personal_res = evaluate_loan_policy(
            "personal",
            {"net_monthly_salary": Decimal("45000.00"), "existing_monthly_emis": Decimal("5000.00")},
        )
        assert isinstance(personal_res.available_emi_capacity, Decimal)
        assert not isinstance(personal_res.available_emi_capacity, float)

        business_res = evaluate_loan_policy(
            "business",
            {
                "monthly_sales": Decimal("1200000.00"),
                "average_daily_balance": Decimal("80000.00"),
                "registration_date": datetime.date(2022, 1, 1),
                "evaluation_date": datetime.date(2026, 11, 23),
            },
        )
        assert isinstance(business_res.business_vintage_years, Decimal)
        assert not isinstance(business_res.business_vintage_years, float)

        home_res = evaluate_loan_policy(
            "home",
            {"property_value": Decimal("6000000.00")},
        )
        assert isinstance(home_res.indicative_loan_envelope_max, Decimal)
        assert not isinstance(home_res.indicative_loan_envelope_max, float)
