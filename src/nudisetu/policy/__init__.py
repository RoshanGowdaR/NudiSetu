"""NudiSetu deterministic lending policy and qualification screening engine.

CODE DECIDES. LLM SPEAKS.
"""

from nudisetu.policy.constants import (
    POLICY_NAME,
    POLICY_VERSION,
    PERSONAL_FOIR_CEILING_TIER1,
    PERSONAL_FOIR_CEILING_TIER2,
    PERSONAL_SALARY_FOIR_TIER_THRESHOLD,
    PERSONAL_SALARY_DOC_THRESHOLD,
    BUSINESS_SALES_TURNOVER_THRESHOLD,
    BUSINESS_ADB_BENCHMARK,
    HOME_LOAN_INDICATIVE_LTV_RATIO,
    FLAG_INDICATIVE_LTV_EXCEEDED,
    STANDARD_POLICY_DISCLAIMER,
)
from nudisetu.policy.schemas import (
    DocumentRequirement,
    PolicyChecklistResult,
    PersonalLoanPolicyInput,
    BusinessLoanPolicyInput,
    HomeLoanPolicyInput,
    PolicyEvaluationResult,
)
from nudisetu.policy.personal import (
    calculate_foir,
    calculate_available_emi,
    generate_personal_loan_documents,
    evaluate_personal_loan,
)
from nudisetu.policy.business import (
    calculate_registration_vintage_years,
    get_calendar_anniversary,
    is_vintage_strictly_greater,
    generate_business_loan_documents,
    evaluate_business_loan,
)
from nudisetu.policy.home import (
    calculate_indicative_ltv,
    generate_home_loan_documents,
    evaluate_home_loan,
)
from nudisetu.policy.engine import evaluate_loan_policy
from nudisetu.policy.service import persist_qualification_decision

__all__ = [
    "POLICY_NAME",
    "POLICY_VERSION",
    "PERSONAL_FOIR_CEILING_TIER1",
    "PERSONAL_FOIR_CEILING_TIER2",
    "PERSONAL_SALARY_FOIR_TIER_THRESHOLD",
    "PERSONAL_SALARY_DOC_THRESHOLD",
    "BUSINESS_SALES_TURNOVER_THRESHOLD",
    "BUSINESS_ADB_BENCHMARK",
    "HOME_LOAN_INDICATIVE_LTV_RATIO",
    "FLAG_INDICATIVE_LTV_EXCEEDED",
    "STANDARD_POLICY_DISCLAIMER",
    "DocumentRequirement",
    "PolicyChecklistResult",
    "PersonalLoanPolicyInput",
    "BusinessLoanPolicyInput",
    "HomeLoanPolicyInput",
    "PolicyEvaluationResult",
    "calculate_foir",
    "calculate_available_emi",
    "generate_personal_loan_documents",
    "evaluate_personal_loan",
    "calculate_registration_vintage_years",
    "get_calendar_anniversary",
    "is_vintage_strictly_greater",
    "generate_business_loan_documents",
    "evaluate_business_loan",
    "calculate_indicative_ltv",
    "generate_home_loan_documents",
    "evaluate_home_loan",
    "evaluate_loan_policy",
    "persist_qualification_decision",
]
