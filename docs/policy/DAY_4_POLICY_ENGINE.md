# NudiSetu Day 4: Deterministic Loan Policy & Qualification Engine

**Date:** 2026-11-23  
**Status:** Completed & Accepted  
**Component:** `src/nudisetu/policy/`  
**Core Architectural Axiom:** **"CODE DECIDES. LLM SPEAKS."**  
**Policy Version:** `2026.11.14` (Reference Baseline: November 14, 2026)  

---

## 1. Architectural Overview & Separation of Concerns

The Day 4 milestone delivers the core financial evaluation foundation for NudiSetu. It operationalizes deterministic business rules across three primary lending products: **Personal Loans**, **MSME Business Loans**, and **Residential Home Loans**.

### Key Architectural Boundaries:
- **Zero LLM Interference:** No AI model or conversational component has access to evaluate eligibility, calculate debt ratios, or modify lending rules. The LLM functions strictly as a conversational presentation interface.
- **Protocol Independence:** The policy engine is implemented as a pure application logic layer in `src/nudisetu/policy/`, completely independent of HTTP routing, WebSockets, speech recognition, speech synthesis, and database drivers.
- **Strict Decimal Precision:** All monetary amounts, ratios, and percentages are computed exclusively using Python `decimal.Decimal` with explicit quantization (`ROUND_HALF_UP`). Zero floating-point arithmetic is permitted.

```mermaid
flowchart TD
    A["Voice/Web User Input"] --> B["Deterministic Input Schema<br/>(Personal/Business/Home)"]
    B --> C{"Product Dispatcher<br/>(evaluate_loan_policy)"}
    
    C -->|Personal Loan| D["Personal Loan Engine<br/>- FOIR Calculation<br/>- Available EMI Capacity<br/>- Salary Document Boundaries"]
    C -->|Business Loan| E["Business Loan Engine<br/>- Sales Turnover Tiers<br/>- Calendar Vintage Logic<br/>- Conditional FSSAI Check"]
    C -->|Home Loan| F["Home Loan Engine<br/>- 80% Indicative LTV<br/>- Title Doc Checklist<br/>- Income Bifurcation"]
    C -->|Unsupported Product| G["Unsupported Product Handler<br/>(unsupported_product_or_lender)"]

    D --> H["PolicyEvaluationResult<br/>(Screening Status + Checklist + Trace)"]
    E --> H
    F --> H
    G --> H

    H --> I["Persistence Service<br/>(persist_qualification_decision)"]
    I --> J[("PostgreSQL 16<br/>qualification_decisions<br/>document_checklists<br/>audit_events")]
```

---

## 2. Product Policy Specifications

### 2.1 Personal Loan Policy Engine (`personal.py`)

#### 1. Mathematical Formulas
$$\text{FOIR (\%)} = \left( \frac{\text{Existing Monthly EMIs} + \text{Proposed Monthly EMI}}{\text{Net Monthly Salary}} \right) \times 100$$

$$\text{Available EMI Capacity} = (\text{Net Monthly Salary} \times \text{Applicable FOIR Ceiling}) - \text{Existing Monthly EMIs}$$

#### 2. FOIR Screening Ceilings & Boundaries
- **Lower Salary Tier ($< ₹35,000.00$):** 60% (0.60) ceiling; indicative tenure 36–60 months.
- **Higher Salary Tier ($\ge ₹35,000.00$):** 70% (0.70) ceiling; indicative tenure 60 months.
- **Boundary Verification:**
  - ₹34,999.99 $\rightarrow$ 60% ceiling ($\text{Available EMI} = ₹20,999.99$).
  - ₹35,000.00 $\rightarrow$ 70% ceiling ($\text{Available EMI} = ₹24,500.00$).
  - ₹35,000.01 $\rightarrow$ 70% ceiling ($\text{Available EMI} = ₹24,500.01$).
- **Negative Available EMI Protection:** If existing EMIs exceed the allowable FOIR ceiling, the negative value is preserved internally, and `FLAG_NEGATIVE_AVAILABLE_EMI` is raised.

#### 3. Document Checklist Boundaries
- **Net Salary $< ₹20,000.00$:** KYC documents only (`doc_aadhaar`, `doc_pan`).
- **Net Salary $\ge ₹20,000.00$:** Full salaried documentation (`doc_salary_slips_3m`, `doc_bank_statements_3m`, `doc_aadhaar`, `doc_pan`).
- **Optional Documents:** Gas utility bill (`doc_gas_bill`), registered rental agreement (`doc_rental_agreement`).
- **Boundary Verification:** Tested at ₹19,999.99, ₹20,000.00, and ₹20,000.01.

#### 4. Customer Interest Guidance
- Starting benchmark: ~12.0% per annum.
- Strictly flagged with `FLAG_INDICATIVE_GUIDANCE_ONLY`; never promised or guaranteed.

---

### 2.2 MSME Business Loan Policy Engine (`business.py`)

#### 1. Turnover & Screening Tiers
| Monthly Sales Turnover | Required Registered Vintage | Required ADB | Indicative Loan Envelope |
| :--- | :--- | :--- | :--- |
| **High Sales Band ($\ge ₹10 \text{ Lakh}$)** | $> 3.0$ Years | $> ₹70,000.00$ | **₹10 Lakh to ₹20 Lakh** |
| **Lower Sales Band ($< ₹10 \text{ Lakh}$)** | $> 1.0$ Year | $\approx ₹70,000.00$ (Approximate benchmark) | **₹5 Lakh to ₹10 Lakh** |

#### 2. Calendar-Aware Anniversary Calculation
- Evaluates registered business vintage using calendar-aware anniversary functions: `get_calendar_anniversary(registration_date, years)` and `is_vintage_strictly_greater()`.
- **Strictly Greater Threshold:**
  - 1 day before anniversary $\rightarrow$ Does not qualify.
  - Exactly on the anniversary date $\rightarrow$ Does not qualify (policy strictly mandates $> 1.0$ or $> 3.0$ years).
  - 1 day after the anniversary date $\rightarrow$ Qualifies for vintage requirement.
- **Leap Year (Feb 29) Handling:**
  - If a business is registered on February 29 (leap year), its anniversary in a standard 365-day non-leap year falls on **March 1**.
  - On February 28 of that non-leap year, only 365 days have elapsed; it does not meet the anniversary.
  - On March 1, exactly 1 calendar anniversary is reached (still not strictly greater).
  - On March 2 (1 day after anniversary), it qualifies as strictly greater than 1 year.
- Rejects future registration dates with `ValueError`.

#### 3. Lower Sales Band ADB Handling
- Because the ~₹70,000 ADB benchmark for sales $< ₹10\text{ Lakh}$ is pending lender confirmation, the engine attaches `FLAG_BUSINESS_BALANCE_CONFIRMATION` to all lower sales band applications.
- If average daily balance $\ge ₹70,000.00$, the application qualifies for initial screening subject to partner lender balance confirmation.
- If average daily balance $< ₹70,000.00$, the applicant is **not unconditionally rejected**. Instead, the engine routes the case to `ScreeningStatusEnum.MANUAL_REVIEW` and raises `FLAG_BUSINESS_BALANCE_CONFIRMATION` for partner lender underwriter discretion.

#### 4. Conditional FSSAI Food Licence
- Automatically attached as a mandatory requirement **only** when `business_type` matches hospitality/food categories (`hotel`, `restaurant`, `hotel_restaurant`, `food_and_beverage`, `bakery`, `food_processing`, `caterer`, `cafe`).
- Strictly excluded for general trade, manufacturing, or service businesses.

---

### 2.3 Residential Home Loan Policy Engine (`home.py`)

#### 1. Indicative Loan-to-Value (LTV) Arithmetic & Manual Review Routing
$$\text{Indicative LTV Reference Amount} = \text{Property Value} \times 0.80$$
- Indicative benchmark: 80% LTV reference, ~9.0% annual interest guidance, 15 years indicative tenure (180 months).
- **Indicative Guidance Rule:** The 80% LTV is indicative guidance based on preliminary market benchmarks, **not** a universal lender hard ceiling or sanction limit.
- **LTV Exceeded Behavior:** If the requested loan amount exceeds 80% of property valuation (e.g. 80.01% or 84% LTV), the application is **never automatically classified as not qualified**.
  - Instead, the engine sets `screening_status = ScreeningStatusEnum.MANUAL_REVIEW`.
  - It generates internal flag `FLAG_INDICATIVE_LTV_EXCEEDED` (`"indicative_ltv_ceiling_exceeded_requires_lender_review"`).
  - It logs an explicit rule outcome explaining the indicative nature of the 80% benchmark.
- **Customer Output Protection:** Customer-facing copy and responses strictly cannot promise or quote an 80% funding limit; all communications are disclaimed as indicative partner-lender screening criteria.

#### 2. Property Document Checklist
- E-Khata or Khata Certificate & Extract (`doc_khata_certificate`)
- Mother Deed establishing root of title (`doc_mother_deed`)
- Registered Sale Deeds tracing ownership (`doc_sale_deeds`)
- Encumbrance Certificate (EC) 2004–present (`doc_encumbrance_certificate_2004_present`)
- Recent Property Tax Paid Receipt (`doc_property_tax_receipt`)
- Sanctioned / Building-Approved Plan (`doc_sanctioned_building_plan`)

#### 3. Income Document Bifurcation
- **Salaried Home Loan Applicants:** Standard 3 months' salary slips and bank statements.
- **Self-Employed Home Loan Applicants:** Proof of business registration and 12 months' business bank statements.

---

## 3. Preliminary Screening Statuses

The qualification engine categorizes each evaluation into strictly one of five approved states:

1. `qualified_for_initial_screening`: Meets all deterministic screening thresholds.
2. `not_qualified_for_initial_screening`: Exceeds FOIR/LTV ceilings or fails minimum vintage/income.
3. `needs_more_information`: Crucial financial inputs are missing (e.g. salary, property value, sales).
4. `manual_review`: Borderline cases, approximate ADB benchmarks, or non-standard documentation.
5. `unsupported_product_or_lender`: Product requested is outside the catalog (e.g. gold loan, education loan).

> **STRICT COMPLIANCE DIRECTIVE:**  
> States named `approved`, `bank_approved`, `guaranteed`, or `sanctioned` are strictly forbidden from existing in code, models, or responses.

---

## 4. PostgreSQL Persistence & Audit Service (`service.py`)

The persistence service writes evaluation results directly to PostgreSQL within an isolated transaction:
1. `qualification_decisions`: Stores evaluated debt ratios, vintage, screening status, and versioned rules JSONB.
2. `document_checklists`: Stores the header record for mandatory and optional document sets.
3. `document_checklist_items`: Individual checklist rows tracking `pending`/`unverified` status.
4. `audit_events`: Stores append-only audit trail logging `QUALIFICATION_DECISION_RECORDED` without PII.

### Database Immutability Finding & Transparency Note:
- **Empirical Permission Audit:** An empirical database audit conducted against the live PostgreSQL 16 instance confirmed that `audit_events` currently has **0 database triggers** and **0 database rules**.
- The default application role `nudisetu_user` possesses all standard DML privileges (`INSERT`, `SELECT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`).
- When tested with live queries, `nudisetu_user` was able to execute `UPDATE` and `DELETE` on `audit_events`.
- **Architectural Reality:** Database-enforced append-only protection is **currently absent**. Immutability is maintained strictly through application-level hygiene (no update/delete methods exist in Python service code).
- **Remediation Recommendation:** Before production deployment, an additive migration must establish:
  1. A PL/pgSQL trigger function `trg_audit_events_immutable` raising an exception `BEFORE UPDATE OR DELETE ON audit_events`.
  2. Postgres role separation granting only `SELECT, INSERT` on `audit_events` to the application runtime user (`nudisetu_app`).

---

## 5. Automated Review & CodeRabbit Transparency

- **Code Review Execution Status:** Static code analysis, security auditing, and boundary verification were performed directly by the Lead Backend Architect using manual inspection and automated pytest test suites. The external CodeRabbit CLI / plugin was not executed in the Windows sandbox environment for this review cycle. All findings, boundary tests, and security validations have been empirically verified and documented.
