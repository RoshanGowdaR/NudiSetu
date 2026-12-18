"""Unified deterministic lending policy evaluator and product dispatcher.

CODE DECIDES. LLM SPEAKS.
Coordinates evaluation across Personal, Business, and Home loan product engines,
and deterministically handles unsupported products and malformed requests.
"""

import datetime
from typing import Any, Dict, Union
from pydantic import ValidationError

from nudisetu.policy.business import evaluate_business_loan
from nudisetu.policy.constants import (
    FLAG_INDICATIVE_GUIDANCE_ONLY,
    POLICY_NAME,
    POLICY_VERSION,
    STANDARD_POLICY_DISCLAIMER,
)
from nudisetu.policy.home import evaluate_home_loan
from nudisetu.policy.personal import evaluate_personal_loan
from nudisetu.policy.schemas import (
    BusinessLoanPolicyInput,
    HomeLoanPolicyInput,
    PersonalLoanPolicyInput,
    PolicyChecklistResult,
    PolicyEvaluationResult,
)
from nudisetu.schemas.enums import ScreeningStatusEnum


def evaluate_loan_policy(
    loan_type: str,
    payload: Union[Dict[str, Any], PersonalLoanPolicyInput, BusinessLoanPolicyInput, HomeLoanPolicyInput],
) -> PolicyEvaluationResult:
    """Evaluate preliminary loan eligibility deterministically based on product type.

    Accepts typed input schemas or raw dictionaries.
    Returns a unified PolicyEvaluationResult.
    """
    evaluated_at = datetime.datetime.now(datetime.timezone.utc)
    normalized_type = loan_type.strip().lower()

    if normalized_type not in ("personal", "business", "home"):
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type=normalized_type,
            screening_status=ScreeningStatusEnum.UNSUPPORTED,
            checklist=PolicyChecklistResult(),
            rejection_reasons=[
                f"Requested product '{loan_type}' is outside the supported lending catalog (supported: personal, business, home)."
            ],
            review_flags=[FLAG_INDICATIVE_GUIDANCE_ONLY],
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )

    try:
        if normalized_type == "personal":
            if isinstance(payload, PersonalLoanPolicyInput):
                input_model = payload
            else:
                input_model = PersonalLoanPolicyInput.model_validate(payload)
            return evaluate_personal_loan(input_model)

        elif normalized_type == "business":
            if isinstance(payload, BusinessLoanPolicyInput):
                input_model = payload
            else:
                input_model = BusinessLoanPolicyInput.model_validate(payload)
            return evaluate_business_loan(input_model)

        else:  # home
            if isinstance(payload, HomeLoanPolicyInput):
                input_model = payload
            else:
                input_model = HomeLoanPolicyInput.model_validate(payload)
            return evaluate_home_loan(input_model)

    except ValidationError as err:
        missing = [str(e["loc"][0]) for e in err.errors() if e["type"] == "missing"]
        reasons = [e["msg"] for e in err.errors()]
        return PolicyEvaluationResult(
            policy_name=POLICY_NAME,
            policy_version=POLICY_VERSION,
            loan_type=normalized_type,
            screening_status=ScreeningStatusEnum.NEEDS_MORE_INFO,
            checklist=PolicyChecklistResult(),
            missing_fields=missing,
            rejection_reasons=reasons,
            review_flags=[FLAG_INDICATIVE_GUIDANCE_ONLY],
            disclaimer=STANDARD_POLICY_DISCLAIMER,
            evaluated_at=evaluated_at,
        )
