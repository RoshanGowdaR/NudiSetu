# Business Rules & Lending Policy Specification: NudiSetu

**Baseline Date:** 2026-11-23  
**Status:** Approved Business Baseline  
**Core Axiom:** **"CODE DECIDES. LLM SPEAKS."**  

All financial calculations, policy comparisons, screening thresholds, and eligibility decisions are computed deterministically in application code. The Large Language Model (LLM) is strictly prohibited from calculating numbers, relaxing thresholds, or promising loan approval.

---

## 1. Personal Loan Business Rules

### 1.1 Mathematical Formulas

#### Fixed Obligation to Income Ratio (FOIR)
$$\text{FOIR (\%)} = \left( \frac{\text{Existing Monthly EMIs} + \text{Proposed Monthly EMI}}{\text{Net Monthly Salary}} \right) \times 100$$

#### Available EMI Capacity
$$\text{Available EMI} = (\text{Net Monthly Salary} \times \text{Applicable FOIR Ceiling}) - \text{Existing Monthly EMIs}$$

### 1.2 Policy Thresholds & Screening Tiers

| Salary Band | Net Monthly Salary | Max FOIR Screening Ceiling | Indicative Tenure | Indicative Interest Rate Guidance |
| :--- | :--- | :--- | :--- | :--- |
| **Tier 1 (Lower Band)** | $< ₹35,000$ | **60%** (0.60) | 3 to 5 years (36–60 months) | Starting ~12.0% p.a. (Indicative only) |
| **Tier 2 (Higher Band)** | $\ge ₹35,000$ | **70%** (0.70) | Up to 5 years (60 months) | Starting ~12.0% p.a. (Indicative only) |

> **MANDATORY COMPLIANCE RULE:**  
> The AI agent must explicitly state that the 12% interest rate and tenure are indicative guidance only and do not constitute a credit quote or guarantee of loan approval.

### 1.3 Personal Loan Document Checklists

#### Salary Band $< ₹20,000$
- **Mandatory Requirements:**
  1. Aadhaar Card (Identity & Address Proof).
  2. PAN Card (Permanent Account Number).
- *Note:* Sub-₹20k applicants typically undergo micro-loan or specialized non-banking financial company (NBFC) qualification requiring physical verification.

#### Salary Band $\ge ₹20,000$
- **Mandatory Requirements:**
  1. Last 3 months' official salary slips.
  2. Last 3 months' bank account statements (reflecting salary credit).
  3. Aadhaar Card.
  4. PAN Card.
- **Optional / Supplementary Documents:**
  1. Recent Gas Utility Bill (as secondary address confirmation).
  2. Valid Registered Rental Agreement (for tenant applicants).

---

## 2. Business Loan Business Rules (Self-Employed / MSME)

### 2.1 Turnover & Screening Thresholds

| Monthly Sales Turnover | Business Registration Vintage Proof | Average Daily Bank Balance (ADB) | Indicative Loan Envelope |
| :--- | :--- | :--- | :--- |
| **High Sales Band ($\ge ₹10 \text{ Lakh}$)** | $> 3$ Years registered vintage | $> ₹70,000$ continuous average | **₹10 Lakh to ₹20 Lakh** |
| **Lower Sales Band ($< ₹10 \text{ Lakh}$)** | $> 1$ Year registered vintage | $\approx ₹70,000$ (Requires lender confirmation) | **₹5 Lakh to ₹10 Lakh** |

> **OPEN POLICY NOTE:**  
> The ADB threshold of ~₹70,000 for applicants with monthly sales below ₹10 Lakh is an indicative benchmark and is flagged in the system as requiring final partner lender confirmation.

### 2.2 Business Loan Document Checklists
- **Mandatory Business Documents:**
  1. Proof of Business Registration (GST Certificate, Shop & Commercial Establishment Certificate / Form C, BBMP Trade Licence, or state equivalent).
  2. Udyam MSME Registration Certificate.
  3. Last 12 months' official bank statements of the primary business account.
  4. Aadhaar Card of the primary proprietor/promoter.
  5. PAN Card of the primary proprietor/promoter and the business entity (if applicable).
- **Conditional Document:**
  6. **FSSAI Food Licence:** Required **only** where the applicant's business category is a hotel, restaurant, bakery, or food processing establishment.

---

## 3. Home Loan & Mortgage Business Rules

### 3.1 Policy & Loan-to-Value (LTV) Guidance
- **Indicative Loan-to-Value (LTV):** Up to **80% LTV** based on certified property valuation for purchase or structural construction.
- **Indicative Interest Rate:** Starts at approximately **9.0% per annum** (guidance benchmark).
- **Indicative Tenure:** 15 years (180 months), extendable up to 20–30 years depending on age and lender.
- **Strict Guardrail:** LTV ratios and 9% rates are strictly informational estimates and cannot be promised.

### 3.2 Property Document Checklist
- **Mandatory Title & Legal Documents:**
  1. **E-Khata** or valid **Khata Certificate & Extract** (A-Khata / verified municipal record).
  2. **Mother Deed** (establishing continuous root of title).
  3. Registered **Sale Deeds** (tracing title sequence).
  4. **Encumbrance Certificate (EC)** spanning from **2004 to present date** (minimum 20+ years continuous search).
  5. Latest **Property Tax Paid Receipt** with active municipal assessment number.
  6. **Sanctioned / Building-Approved Plan** (if construction or completed unit).

### 3.3 Applicant Income Document Bifurcation
- **Salaried Home Loan Applicants:** Must provide the standard salaried document set (3 months' salary slips, 3 months' bank statements, Aadhaar, PAN).
- **Self-Employed / Business Home Loan Applicants:** Must provide the standard business document set (12 months' bank statements, business registration, 2-3 years ITR / financials, Aadhaar, PAN).

---

## 4. Internal Preliminary Screening States

The qualification engine categorizes each processed applicant into one of five deterministic internal states:

```
                                  ┌────────────────────────┐
                                  │   Application Start    │
                                  └───────────┬────────────┘
                                              │
                                              ▼
                                 ┌──────────────────────────┐
                                 │ In-Progress Conversation │
                                 └────────────┬─────────────┘
                                              │
         ┌──────────────────┬─────────────────┼──────────────────┬─────────────────┐
         ▼                  ▼                 ▼                  ▼                 ▼
┌──────────────────┐ ┌──────────────┐ ┌──────────────┐ ┌───────────────────┐ ┌────────────────────┐
│ qualified_for_   │ │ not_         │ │ needs_more_  │ │   manual_review   │ │ unsupported_       │
│ initial_         │ │ qualified_   │ │ information  │ │                   │ │ product_or_lender  │
│ screening        │ │ for_initial_ │ │              │ │                   │ │                    │
│                  │ │ screening    │ │              │ │                   │ │                    │
└──────────────────┘ └──────────────┘ └──────────────┘ └───────────────────┘ └────────────────────┘
```

1. `qualified_for_initial_screening`: Meets FOIR/LTV, income, vintage, and balance screening ceilings.
2. `not_qualified_for_initial_screening`: Exceeds FOIR ceiling, insufficient income/vintage, or declared negative criteria.
3. `needs_more_information`: Key figures missing (e.g., existing EMIs unknown, incomplete bank balance details).
4. `manual_review`: Borderline cases, non-standard business registration, or complex existing debt portfolios.
5. `unsupported_product_or_lender`: Applicant requests financing outside supported categories (e.g., student loans, machinery leasing).

> **CRITICAL RESTRICTION:**  
> These screening states are strictly for **internal lead routing and loan officer triage**. They must **never** be communicated to the customer as an official bank decision or rejection.
