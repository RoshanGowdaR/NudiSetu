# NudiSetu Day 3: Automated Test Report

**Date:** 2026-11-23  
**Test Framework:** Pytest 9.2.0 / pytest-asyncio 1.5.0 / AnyIO 4.16.0  
**Runtime:** Python 3.14.0 (AMD64 Windows 11)  
**Database:** PostgreSQL 16 (Local Docker container `nudisetu_postgres` on `127.0.0.1:5432`)  
**Overall Result:** **52 PASSED, 0 FAILED, 0 SKIPPED, 0 WARNINGS**  
**Total Test Execution Time:** 1.84 seconds  

---

## 1. Executive Summary

Day 3 testing validated the complete business data foundation across both isolated unit test environments and live PostgreSQL 16 transactions. Every architectural guarantee—including foreign key integrity, unique constraints, check constraints, financial decimal precision, transactional rollback isolation, and live HTTP health reporting—was confirmed through automated test execution.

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
collecting ... collected 52 items

tests/integration/test_business_data_integration.py::test_customer_lifecycle_and_defaults PASSED [  1%]
tests/integration/test_business_data_integration.py::test_customer_phone_hash_unique_constraint PASSED [  3%]
tests/integration/test_business_data_integration.py::test_customer_consent_relationship PASSED [  5%]
tests/integration/test_business_data_integration.py::test_lead_foreign_key_enforcement PASSED [  7%]
tests/integration/test_business_data_integration.py::test_loan_application_financial_precision_and_details PASSED [  9%]
tests/integration/test_business_data_integration.py::test_loan_application_check_constraint_requested_amount PASSED [ 11%]
tests/integration/test_business_data_integration.py::test_qualification_decision_and_screening_statuses PASSED [ 13%]
tests/integration/test_business_data_integration.py::test_document_checklist_and_cascade PASSED [ 15%]
tests/integration/test_business_data_integration.py::test_voice_session_and_events PASSED [ 17%]
tests/integration/test_business_data_integration.py::test_audit_event_logging PASSED [ 19%]
tests/integration/test_business_data_integration.py::test_transaction_rollback_guarantee PASSED [ 21%]
tests/integration/test_postgres_integration.py::test_real_postgres_connection_and_ping PASSED [ 23%]
tests/integration/test_postgres_integration.py::test_real_postgres_session_query PASSED [ 25%]
tests/unit/test_app_import.py::test_app_import PASSED                    [ 26%]
tests/unit/test_app_import.py::test_storage_package_import PASSED        [ 28%]
tests/unit/test_app_import.py::test_config_package_import PASSED         [ 30%]
tests/unit/test_business_models.py::TestModelTableNames::test_all_15_tablenames PASSED [ 32%]
tests/unit/test_business_models.py::TestModelInstantiation::test_customer_instantiation PASSED [ 34%]
tests/unit/test_business_models.py::TestModelInstantiation::test_lead_instantiation PASSED [ 36%]
tests/unit/test_business_models.py::TestModelInstantiation::test_loan_application_instantiation PASSED [ 38%]
tests/unit/test_business_models.py::TestModelInstantiation::test_audit_event_instantiation PASSED [ 40%]
tests/unit/test_business_models.py::TestModelMetadataConstraints::test_metadata_naming_convention PASSED [ 42%]
tests/unit/test_config.py::test_settings_default_values PASSED           [ 44%]
tests/unit/test_config.py::test_settings_rejects_non_localhost_binding PASSED [ 46%]
tests/unit/test_config.py::test_settings_rejects_invalid_port PASSED     [ 48%]
tests/unit/test_config.py::test_settings_rejects_invalid_pool_size PASSED [ 50%]
tests/unit/test_config.py::test_safe_database_url_creation PASSED        [ 51%]
tests/unit/test_config.py::test_credentials_not_exposed_in_repr PASSED   [ 53%]
tests/unit/test_health_endpoints.py::test_health_live_endpoint_succeeds_without_database PASSED [ 55%]
tests/unit/test_health_endpoints.py::test_health_ready_endpoint_failure_when_database_unavailable PASSED [ 57%]
tests/unit/test_health_endpoints.py::test_health_ready_endpoint_success_when_database_available PASSED [ 59%]
tests/unit/test_health_endpoints.py::test_health_endpoints_do_not_leak_credentials PASSED [ 61%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_language_enum PASSED [ 63%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_customer_status_enum PASSED [ 65%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_loan_type_enum PASSED [ 67%]
tests/unit/test_pydantic_schemas.py::TestEnums::test_screening_status_enum PASSED [ 69%]
tests/unit/test_pydantic_schemas.py::TestCustomerSchemas::test_customer_create_valid PASSED [ 71%]
tests/unit/test_pydantic_schemas.py::TestCustomerSchemas::test_customer_create_invalid_phone_hash_length PASSED [ 73%]
tests/unit/test_pydantic_schemas.py::TestCustomerSchemas::test_customer_consent_create_valid PASSED [ 75%]
tests/unit/test_pydantic_schemas.py::TestLeadSchemas::test_lead_create_valid PASSED [ 76%]
tests/unit/test_loan_applicationSchemas::test_loan_application_create_valid_personal PASSED [ 78%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_loan_application_rejects_zero_or_negative_amount PASSED [ 80%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_loan_application_rejects_zero_or_negative_tenure PASSED [ 82%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_business_loan_detail_valid PASSED [ 84%]
tests/unit/test_pydantic_schemas.py::TestLoanApplicationSchemas::test_home_loan_detail_valid PASSED [ 86%]
tests/unit/test_pydantic_schemas.py::TestQualificationDecisionSchemas::test_all_five_screening_statuses_accepted PASSED [ 88%]
tests/unit/test_pydantic_schemas.py::TestSessionAndHandoverSchemas::test_voice_session_create PASSED [ 90%]
tests/unit/test_pydantic_schemas.py::TestSessionAndHandoverSchemas::test_callback_request_create PASSED [ 92%]
tests/unit/test_pydantic_schemas.py::TestSessionAndHandoverSchemas::test_human_handover_create PASSED [ 94%]
tests/unit/test_session_lifecycle.py::test_session_lifecycle_success PASSED [ 96%]
tests/unit/test_session_lifecycle.py::test_session_lifecycle_rollback_on_exception PASSED [ 98%]
tests/unit/test_session_lifecycle.py::test_close_engine_disposal PASSED  [100%]

============================= 52 passed in 1.84s ==============================
```

---

## 3. Coverage by Component

| Suite | Module / Path | Tests | Coverage Scope | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Integration** | `tests/integration/test_business_data_integration.py` | 11 | Real PostgreSQL transactions, foreign key cascades, unique constraints, check constraints, NUMERIC(12,2) precision, and rollbacks | **11 Passed** |
| **Integration** | `tests/integration/test_postgres_integration.py` | 2 | Real engine connection ping and AsyncSession scalar execution | **2 Passed** |
| **Unit** | `tests/unit/test_pydantic_schemas.py` | 17 | Pydantic v2 schemas, validations, enum bounds, negative number rejections | **17 Passed** |
| **Unit** | `tests/unit/test_business_models.py` | 6 | SQLAlchemy 2.0 ORM tablenames, model instantiations, metadata naming conventions | **6 Passed** |
| **Unit** | `tests/unit/test_health_endpoints.py` | 4 | FastAPI `/health/live` and `/health/ready` isolated route tests | **4 Passed** |
| **Unit** | `tests/unit/test_config.py` | 6 | Safe config loading, validation, credential masking in repr | **6 Passed** |
| **Unit** | `tests/unit/test_session_lifecycle.py` | 3 | AsyncSession context manager commit/rollback lifecycle | **3 Passed** |
| **Unit** | `tests/unit/test_app_import.py` | 3 | Package imports and clean dependency hierarchy | **3 Passed** |

---

## 4. Live API Health Probe Verification

Probing the running FastAPI/Uvicorn server (`http://127.0.0.1:8000`) yielded immediate 200 OK responses with real database readiness confirmed:

- **Liveness Probe:**
  ```http
  GET /health/live HTTP/1.1
  Host: 127.0.0.1:8000
  ```
  ```json
  HTTP/1.1 200 OK
  {
    "status": "alive",
    "service": "nudisetu",
    "version": "0.1.0"
  }
  ```

- **Readiness Probe:**
  ```http
  GET /health/ready HTTP/1.1
  Host: 127.0.0.1:8000
  ```
  ```json
  HTTP/1.1 200 OK
  {
    "status": "ready",
    "database": "connected"
  }
  ```
