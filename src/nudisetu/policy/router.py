"""Internal development evaluation endpoint for testing deterministic policy logic."""

from typing import Any, Dict
from fastapi import APIRouter, Depends, HTTPException, Query, status

from nudisetu.config import Settings, get_settings
from nudisetu.policy.engine import evaluate_loan_policy
from nudisetu.policy.schemas import PolicyEvaluationResult

internal_policy_router = APIRouter(
    prefix="/internal/policy",
    tags=["Internal Policy Engine"],
)


@internal_policy_router.post(
    "/evaluate",
    response_model=PolicyEvaluationResult,
    status_code=status.HTTP_200_OK,
    summary="Internal Preliminary Policy Evaluation (Development Tooling Only)",
    description=(
        "Internal development endpoint for testing the deterministic loan policy engine. "
        "Strictly prohibited from public exposure to applicants or customers."
    ),
)
async def evaluate_policy_endpoint(
    payload: Dict[str, Any],
    loan_type: str = Query(..., description="Loan product type: personal, business, home"),
    settings: Settings = Depends(get_settings),
) -> PolicyEvaluationResult:
    """Evaluate synthetic development payload through deterministic loan policy."""
    # Ensure this development endpoint cannot be executed in production
    if settings.environment == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Internal evaluation endpoint is strictly disabled in production environment.",
        )

    return evaluate_loan_policy(loan_type=loan_type, payload=payload)
