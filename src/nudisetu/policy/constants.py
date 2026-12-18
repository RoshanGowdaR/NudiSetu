"""Lending policy constants, thresholds, and version identifiers."""

from decimal import Decimal

# Policy Identification (Consolidated Business Requirements Baseline: Nov 14, 2026)
POLICY_NAME = "NUDISETU_LENDING_POLICY"
POLICY_VERSION = "2026.11.14"

# ---------------------------------------------------------------------------
# Personal Loan Thresholds & Guidance
# ---------------------------------------------------------------------------
# Salary Threshold for FOIR Ceiling Selection
PERSONAL_SALARY_FOIR_TIER_THRESHOLD = Decimal("35000.00")

# FOIR Screening Ceilings
PERSONAL_FOIR_CEILING_TIER1 = Decimal("0.60")  # 60% for salary < 35,000
PERSONAL_FOIR_CEILING_TIER2 = Decimal("0.70")  # 70% for salary >= 35,000

# Salary Threshold for Document Checklist Bifurcation
PERSONAL_SALARY_DOC_THRESHOLD = Decimal("20000.00")

# Indicative Interest Rate Guidance (Customer-facing starting benchmark; never guaranteed)
PERSONAL_LOAN_INDICATIVE_INTEREST_RATE = Decimal("12.00")

# Indicative Tenure Guidance (Months)
PERSONAL_TENURE_MONTHS_MIN_TIER1 = 36  # 3 years
PERSONAL_TENURE_MONTHS_MAX_TIER1 = 60  # 5 years
PERSONAL_TENURE_MONTHS_TIER2 = 60      # 5 years

# ---------------------------------------------------------------------------
# Business Loan Thresholds & Guidance (MSME / Self-Employed)
# ---------------------------------------------------------------------------
# Monthly Sales Turnover Threshold (₹10 Lakh)
BUSINESS_SALES_TURNOVER_THRESHOLD = Decimal("1000000.00")

# Average Daily Bank Balance (ADB) Requirement
BUSINESS_ADB_BENCHMARK = Decimal("70000.00")

# Registered Business Vintage (Years)
BUSINESS_VINTAGE_YEARS_TIER1 = Decimal("1.0")  # > 1 year for sales < 10 Lakh
BUSINESS_VINTAGE_YEARS_TIER2 = Decimal("3.0")  # > 3 years for sales >= 10 Lakh

# Indicative Loan Range Envelopes (₹)
BUSINESS_LOAN_MIN_TIER1 = Decimal("500000.00")    # 5 Lakh
BUSINESS_LOAN_MAX_TIER1 = Decimal("1000000.00")   # 10 Lakh
BUSINESS_LOAN_MIN_TIER2 = Decimal("1000000.00")   # 10 Lakh
BUSINESS_LOAN_MAX_TIER2 = Decimal("2000000.00")   # 20 Lakh

# ---------------------------------------------------------------------------
# Home Loan Thresholds & Guidance
# ---------------------------------------------------------------------------
# Indicative Loan-to-Value (LTV) Guidance Ceiling (80%)
HOME_LOAN_INDICATIVE_LTV_RATIO = Decimal("0.80")

# Indicative Interest Rate Guidance
HOME_LOAN_INDICATIVE_INTEREST_RATE = Decimal("9.00")

# Indicative Tenure Guidance (Years & Months)
HOME_LOAN_INDICATIVE_TENURE_YEARS = 15
HOME_LOAN_INDICATIVE_TENURE_MONTHS = 180

# ---------------------------------------------------------------------------
# Standard Policy Review Flags
# ---------------------------------------------------------------------------
FLAG_BUSINESS_BALANCE_CONFIRMATION = "business_balance_threshold_requires_lender_confirmation"
FLAG_INDICATIVE_GUIDANCE_ONLY = "indicative_guidance_only"
FLAG_INDICATIVE_LTV_EXCEEDED = "indicative_ltv_ceiling_exceeded_requires_lender_review"
FLAG_MISSING_PROPOSED_EMI = "proposed_emi_not_provided_available_capacity_used"
FLAG_NEGATIVE_AVAILABLE_EMI = "negative_available_emi_capacity_existing_obligations_exceed_ceiling"

# Standard Customer-Facing Disclaimer
STANDARD_POLICY_DISCLAIMER = (
    "All tenure, interest rates, and loan amount envelopes provided are indicative guidance only "
    "based on preliminary deterministic screening criteria and do not constitute an official credit "
    "quote, sanction, or guarantee of loan approval by NudiSetu or partner lending institutions."
)
