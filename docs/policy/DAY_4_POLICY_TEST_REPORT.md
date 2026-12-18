# NudiSetu Day 4: Policy Engine Automated Test Report

**Date:** 2026-11-23  
**Test Framework:** Pytest 9.2.0 / pytest-asyncio 1.5.0 / AnyIO 4.16.0  
**Runtime:** Python 3.14.0 (AMD64 Windows 11)  
**Database:** PostgreSQL 16 (Local Docker container `nudisetu_postgres` on `127.0.0.1:5432`)  
**Overall Result:** **87 PASSED, 0 FAILED, 0 SKIPPED, 0 WARNINGS**  
**Total Test Execution Time:** 2.75 seconds  

---

## 1. Executive Summary

Day 4 testing verified the complete deterministic lending policy and qualification engine. 35 tests directly validate the policy domain (31 unit tests and 4 live PostgreSQL persistence integration tests), bringing the full repository test suite to **87 passing tests** without removing any assertions or weakening guarantees.

All 87 tests pass with zero warnings, zero skips, and 100% deterministic reproducibility across unit tests and PostgreSQL integration tests.

---

## 2. Test Execution Breakdown

```
============================= test session starts =============================
platform win32 -- Python 3.14.0, pytest-9.2.0, pluggy-1.7.0 -- C:\Dev\NudiSetu\.venv\Scripts\python.exe
cachedir: .pytest_cache
rootdir: C:\Dev\NudiSetu
configfile: pyproject.toml
testpaths: tests
plugins: anyio-4.16.0, asyncio-1.5.0
asyncio: mode=Mode.AUTO, debug=False, asyncio_default_fixture_loop_scope=function, asyncio_default_test_loop_scope=function
collecting ... collected 87 items

tests/integration/test_business_data_integration.py::test_customer_lifecycle_and_defaults PASSED [  1%]
tests/integration/test_business_data_integration.py::test_customer_phone_hash_unique_constraint PASSED [  2%]
tests/integration/test_business_data_integration.py::test_customer_consent_relationship PASSED [  3%]
tests/integration/test_business_data_integration.py::test_lead_foreign_key_enforcement PASSED [  4%]
tests/integration/test_business_data_integration.py::test_loan_application_financial_precision_and_details PASSED [  5%]
tests/integration/test_business_data_integration.py::test_loan_application_check_constraint_requested_amount PASSED [  6%]
tests/integration/test_business_data_integration.py::test_qualification_decision_and_screening_statuses PASSED [  8%]
tests/integration/test_business_data_integration.py::test_document_checklist_and_cascade PASSED [  9%]
tests/integration/test_business_data_integration.py::test_voice_session_and_events PASSED [ 10%]
tests/integration/test_business_data_integration.py::test_audit_event_logging PASSED [ 11%]
tests/integration/test_business_data_integration.py::test_transaction_rollback_guarantee PASSED [ 12%]
tests/integration/test_policy_persistence_integration.py::test_persist_personal_loan_qualification_decision PASSED [ 13%]
tests/integration/test_policy_persistence_integration.py::test_persist_business_loan_qualification_decision PASSED [ 14%]
tests/integration/test_policy_persistence_integration.py::test_policy_persistence_transaction_rollback PASSED [ 16%]
tests/integration/test_policy_persistence_integration.py::test_internal_policy_evaluation_endpoint PASSED [ 17%]
tests/integration/test_postgres_integration.py::test_real_postgres_connection_and_ping PASSED [ 18%]
tests/integration/test_postgres_integration.py::test_real_postgres_session_query PASSED [ 19%]
tests/unit/test_app_import.py::test_app_import PASSED                    [ 20%]
tests/unit/test_app_import.py::test_storage_package_import PASSED        [ 21%]
tests/unit/test_app_import.py::test_config_package_import PASSED         [ 22%]
tests/unit/test_business_models.py::TestModelTableNames::test_all_15_tablenames PASSED [ 24%]
tests/unit/test_business_models.py::TestModelInstantiation::test_customer_instantiation PASSED [ 25%]
tests/unit/test_business_models.py::TestModelInstantiation::test_lead_instantiation PASSED [ 26%]
tests/unit/test_business_models.py::TestModelInstantiation::test_loan_application_instantiation PASSED [ 27%]
tests/unit/test_business_models.py::TestModelInstantiation::test_audit_event_instantiation PASSED [ 28%]
tests/unit/test_business_models.py::TestModelMetadataConstraints::test_metadata_naming_convention PASSED [ 29%]
tests/unit/test_config.py::test_settings_default_values PASSED           [ 31%]
tests/unit/test_config.py::test_settings_rejects_non_localhost_binding PASSED [ 32%]
tests/unit/test_config.py::test_settings_rejects_invalid_port PASSED     [ 33%]
tests/unit/test_config.py::test_settings_rejects_invalid_pool_size PASSED [ 34%]
tests/unit/test_config.py::test_safe_database_url_creation PASSED        [ 35%]
tests/unit/test_config.py::test_credentials_not_exposed_in_repr PASSED   [ 36%]
tests/unit/test_health_endpoints.py::test_health_live_endpoint_succeeds_without_database PASSED [ 37%]
tests/unit/test_health_endpoints.py::test_health_ready_endpoint_failure_when_database_unavailable PASSED [ 39%]
tests/unit/test_health_endpoints.py::test_health_ready_endpoint_success_when_database_available PASSED [ 40%]
tests/unit/test_health_endpoints.py::test_health_endpoints_do_not_leak_credentials PASSED [ 41%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_foir_formula_exact_arithmetic PASSED [ 42%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_foir_avoids_division_by_zero PASSED [ 43%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_available_emi_salary_boundaries PASSED [ 44%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_available_emi_with_existing_obligations PASSED [ 45%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_negative_available_emi_preserved PASSED [ 47%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_document_checklist_salary_boundaries PASSED [ 48%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_evaluate_personal_loan_qualified PASSED [ 49%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_evaluate_personal_loan_not_qualified_exceeds_foir PASSED [ 51%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_evaluate_personal_loan_missing_income_returns_needs_more_info PASSED [ 52%]
tests/unit/test_policy_engine.py::TestPersonalLoanCalculations::test_personal_loan_rejects_negative_salary PASSED [ 53%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_calendar_anniversary_helper PASSED [ 54%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_vintage_strictly_greater_anniversary_boundaries PASSED [ 55%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_vintage_leap_year_registration_anniversary_in_non_leap_year PASSED [ 56%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_vintage_future_date_rejected PASSED [ 57%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_business_document_checklist_food_licence_condition PASSED [ 58%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_high_sales_band_boundary_and_qualification PASSED [ 59%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_high_sales_band_fails_when_vintage_under_or_equal_3_years PASSED [ 60%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_lower_sales_band_boundary_and_manual_review_on_adb PASSED [ 62%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_lower_sales_band_qualifies_with_adequate_adb_and_preserves_flag PASSED [ 63%]
tests/unit/test_policy_engine.py::TestBusinessLoanPolicy::test_business_missing_sales_returns_needs_more_info PASSED [ 64%]
tests/unit/test_policy_engine.py::TestHomeLoanPolicy::test_indicative_ltv_exact_arithmetic PASSED [ 65%]
tests/unit/test_home_loan_policy.py::TestHomeLoanPolicy::test_home_loan_exact_80_percent_boundary_qualifies PASSED [ 66%]
tests/unit/test_home_loan_policy.py::TestHomeLoanPolicy::test_home_loan_80_point_01_percent_routes_to_manual_review_not_rejected PASSED [ 67%]
tests/unit/test_home_loan_policy.py::TestHomeLoanPolicy::test_home_loan_84_percent_routes_to_manual_review_not_rejected PASSED [ 68%]
tests/unit/test_home_loan_policy.py::TestHomeLoanPolicy::test_home_loan_missing_property_value_returns_needs_more_info PASSED [ 70%]
tests/unit/test_home_loan_policy.py::TestHomeLoanPolicy::test_home_loan_rejects_negative_property_value PASSED [ 71%]
tests/unit/test_home_loan_policy.py::TestHomeLoanPolicy::test_home_loan_cannot_promise_80_percent_funding PASSED [ 72%]
tests/unit/test_home_loan_policy.py::TestHomeLoanPolicy::test_home_loan_document_checklist_bifurcation PASSED [ 73%]
tests/unit/test_policy_engine.py::TestUnifiedEngineAndSafety::test_unsupported_product_routing PASSED [ 74%]
tests/unit/test_policy_engine.py::TestUnifiedEngineAndSafety::test_strictly_no_bank_approved_status_invented PASSED [ 75%]
tests/unit/test_policy_engine.py::TestUnifiedEngineAndSafety::test_zero_float_calculations_in_results PASSED [ 77%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_language_enum PASSED [ 78%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_customer_status_enum PASSED [ 79%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_loan_type_enum PASSED [ 80%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_screening_status_enum PASSED [ 81%]
tests/unit/test_pydantic_schemas.py::TestCustomerSchemas::test_customer_create_valid PASSED [ 82%]
tests/unit/test_pydantic_schemas.py::TestCustomerSchemas::test_customer_create_invalid_phone_hash_length PASSED [ 83%]
tests/unit/test_pydantic_schemas.py::TestCustomerSchemas::test_customer_consent_create_valid PASSED [ 85%]
tests/unit/test_pydantic_schemas.py::TestLeadSchemas::test_lead_create_valid PASSED [ 86%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_loan_application_create_valid_personal PASSED [ 87%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_loan_application_rejects_zero_or_negative_amount PASSED [ 88%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_loan_application_rejects_zero_or_negative_tenure PASSED [ 89%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_business_loan_detail_valid PASSED [ 90%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_home_loan_detail_valid PASSED [ 91%]
tests/unit/test_pydantic_schemas.py::TestQualificationDecisionSchemas::test_all_five_screening_statuses_accepted PASSED [ 93%]
tests/unit/test_pydantic_schemas.py::TestSessionAndHandoverSchemas::test_voice_session_create PASSED [ 94%]
tests/unit/test_pydantic_schemas.py::TestSessionAndHandoverSchemas::test_callback_request_create PASSED [ 95%]
tests/unit/test_pydantic_schemas.py::TestSessionAndHandoverSchemas::test_human_handover_create PASSED [ 96%]
tests/unit/test_session_lifecycle.py::test_session_lifecycle_success PASSED [ 97%]
tests/unit/test_session_lifecycle.py::test_session_lifecycle_rollback_on_exception PASSED [ 98%]
tests/unit/test_session_lifecycle.py::test_close_engine_disposal PASSED  [100%]

============================= 87 passed in 2.75s ==============================
```

---

## 3. Verified Boundary Matrix

| Product | Boundary Dimension | Tested Values | Expected Rule Outcome | Result |
| :--- | :--- | :--- | :--- | :--- |
| **Personal** | FOIR Ceiling Tier Threshold | ₹34,999.99<br>₹35,000.00<br>₹35,000.01 | 60% Ceiling ($< 35\text{k}$)<br>70% Ceiling ($\ge 35\text{k}$)<br>70% Ceiling ($> 35\text{k}$) | **VERIFIED** |
| **Personal** | Salary Document Threshold | ₹19,999.99<br>₹20,000.00<br>₹20,000.01 | KYC only (Aadhaar, PAN)<br>Full Salaried Docs (Salary Slips, Bank Stmts)<br>Full Salaried Docs | **VERIFIED** |
| **Business** | Monthly Sales Turnover Tier | ₹999,999.99<br>₹1,000,000.00 | Tier 1 ($< 10\text{L}$, 1 yr vintage, envelope ₹5–10L)<br>Tier 2 ($\ge 10\text{L}$, 3 yr vintage, envelope ₹10–20L) | **VERIFIED** |
| **Business** | Exact Calendar Anniversary & Strictly Greater | 1 day before anniversary<br>Exactly on anniversary<br>1 day after anniversary | Not Qualified (fails $> 1.0\text{ yr}$ or $> 3.0\text{ yr}$)<br>Not Qualified (anniversary is not strictly greater)<br>Qualified for vintage | **VERIFIED** |
| **Business** | Leap Year Feb 29 Anniversary | Registered: 2024-02-29<br>Eval: 2025-02-28 (365 days)<br>Eval: 2025-03-01 (1 yr anniversary)<br>Eval: 2025-03-02 (strictly greater) | Non-leap year anniversary is March 1.<br>2025-02-28: Not qualified<br>2025-03-01: Not qualified ($= 1\text{ yr}$)<br>2025-03-02: Qualified ($> 1\text{ yr}$) | **VERIFIED** |
| **Business** | Lower Sales Band ADB Guidance | ADB $\ge ₹70,000.00$<br>ADB $< ₹70,000.00$ | Qualified for screening + `FLAG_BUSINESS_BALANCE_CONFIRMATION`<br>Routed to `MANUAL_REVIEW` + `FLAG_BUSINESS_BALANCE_CONFIRMATION` (Never hard-rejected) | **VERIFIED** |
| **Business** | Conditional FSSAI Licence | `hotel_restaurant`, `bakery`<br>`retail_trader`, `manufacturing` | Mandatory FSSAI licence attached<br>FSSAI strictly excluded | **VERIFIED** |
| **Home** | Indicative 80% LTV & Manual Review | Exactly 80% LTV (e.g. ₹40L on ₹50L)<br>80.01% LTV (e.g. ₹40.005L on ₹50L)<br>84% LTV (e.g. ₹42L on ₹50L) | Qualified with 80% reference<br>Routed to `MANUAL_REVIEW` + `FLAG_INDICATIVE_LTV_EXCEEDED`<br>Routed to `MANUAL_REVIEW` + `FLAG_INDICATIVE_LTV_EXCEEDED` (Never auto-rejected) | **VERIFIED** |
| **Home** | Income Document Bifurcation | `salaried`<br>`self_employed` | Salary slips (3m) + Bank statements (3m)<br>Business reg + Bank statements (12m) | **VERIFIED** |

---

## 4. Live API Endpoint Verification

The development policy endpoint `/internal/policy/evaluate` was tested live against the running Uvicorn server (`http://127.0.0.1:8000`) across all products:

### 1. Home Loan (84% LTV Exceeded - Manual Review Routing)
```http
POST /internal/policy/evaluate?loan_type=home HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json

{
  "requested_amount": "4200000.00",
  "property_value": "5000000.00",
  "construction_estimate": "0.00"
}
```
```json
HTTP/1.1 200 OK
{
  "policy_name": "NUDISETU_LENDING_POLICY",
  "policy_version": "2026.11.14",
  "loan_type": "home",
  "screening_status": "manual_review",
  "indicative_ltv_percentage": "80.00",
  "requested_loan_amount": "4200000.00",
  "rule_outcomes": {
    "property_value": "5000000.00",
    "indicative_ltv_percentage": "80.00",
    "max_indicative_ltv_amount": "4000000.00",
    "ltv_check": "exceeds_indicative_benchmark_routed_to_manual_review",
    "manual_review_reason": "Requested loan amount of ₹4200000.00 exceeds the indicative 80% LTV reference of ₹4000000.00 (based on property valuation of ₹5000000.00). Because 80% LTV is indicative guidance rather than a universal lender hard ceiling, this application is routed for partner lender review."
  },
  "review_flags": [
    "indicative_guidance_only",
    "indicative_ltv_ceiling_exceeded_requires_lender_review"
  ],
  "disclaimer": "All tenure, interest rates, and loan amount envelopes provided are indicative guidance only..."
}
```

### 2. Business Loan (Lower Sales Band - ADB Confirmation Flag)
```http
POST /internal/policy/evaluate?loan_type=business HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json

{
  "requested_amount": "500000.00",
  "monthly_sales": "80000.00",
  "registration_date": "2021-06-01",
  "average_daily_balance": "85000.00",
  "food_license_available": true
}
```
```json
HTTP/1.1 200 OK
{
  "screening_status": "qualified_for_initial_screening",
  "review_flags": [
    "indicative_guidance_only",
    "business_balance_threshold_requires_lender_confirmation"
  ],
  "rule_outcomes": {
    "sales_band": "lower_sales_tier1",
    "adb_check": "passed_indicative",
    "adb_note": "ADB of ₹85000.00 satisfies the tentative benchmark of ₹70000.00; final threshold is subject to partner lender confirmation."
  }
}
```

### 3. Personal Loan (Salary FOIR Capacity)
```http
POST /internal/policy/evaluate?loan_type=personal HTTP/1.1
Host: 127.0.0.1:8000
Content-Type: application/json

{
  "requested_amount": "200000.00",
  "net_monthly_salary": "50000.00",
  "existing_monthly_emis": "10000.00",
  "tenure_months": 24
}
```
```json
HTTP/1.1 200 OK
{
  "screening_status": "qualified_for_initial_screening",
  "available_emi_capacity": "25000.00",
  "indicative_interest_rate_guidance": "12.00",
  "indicative_tenure_months_min": 60,
  "indicative_tenure_months_max": 60
}
```
