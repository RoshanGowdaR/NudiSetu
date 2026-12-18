# Unresolved Business Questions & Policy Grey Areas

**Document Version:** 1.0.0  
**Effective Date:** 2026-11-23  
**Status:** Open for Stakeholder Review  

---

## 1. Overview & Protocol

To adhere to the core engineering principle **"CODE DECIDES. LLM SPEAKS."**, the NudiSetu system does not guess, fabricate, or invent business policy. Where lending rules, eligibility cutoffs, or lender partnerships lack verified documentation, the policy engine marks the application for `manual_review` or flags the parameter as indicative.

The following unresolved business questions have been isolated from the requirements baseline and require formal lender/business stakeholder sign-off.

---

## 2. Policy Grey Areas & Open Question Registry

| ID | Domain | Unresolved Policy Question | Impact on Policy Engine | Default Day 1 Handling Strategy | Risk Level |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **OQ-01** | Credit Bureau | **Exact Minimum CIBIL Score Cutoff**<br>What is the definitive minimum credit score required for Personal, Business, and Home Loans? | STT entity parser can collect reported CIBIL, but policy engine cannot disqualify solely on score. | Collect declared score if offered; if $<650$, route to `manual_review` without issuing automated rejection. | **HIGH** |
| **OQ-02** | Loan Limits | **Universal Minimum & Maximum Loan Envelopes**<br>Are there strict floor/ceiling loan caps across each loan product? | Inquiries for very low ($< ₹50,000$) or very high ($> ₹5 \text{ Crore}$) amounts lack deterministic validation bounds. | Accept input within sanity bounds (₹25k to ₹10 Cr); flag extreme values for human officer review. | **MEDIUM** |
| **OQ-03** | Lender Pricing | **Confirmed Lender-Specific Interest Rates & Slabs**<br>What are the exact interest rate bands per credit risk tier for partner lenders? | Agent cannot provide exact EMI quotes or bind partner financial institutions. | State generic benchmark guidance ("starting around 12% for personal, 9% for home") with explicit non-binding disclaimer. | **HIGH** |
| **OQ-04** | Commercial | **Active Lending Partner Network**<br>Which specific Banks / NBFCs are actively integrated for direct lead ingestion? | CRM lead routing cannot deterministically dispatch to specific lender portals. | Ingest all leads into a unified unallocated lead queue for manual broker assignment. | **MEDIUM** |
| **OQ-05** | Income Proof | **Cash Salary Hard-Stop Rules**<br>Is an applicant receiving salary in cash strictly disqualified, or eligible via NBFC physical verification? | Eligibility engine must decide whether cash salary immediately trips `not_qualified_for_initial_screening`. | If salary is cash-based, assign `manual_review` with special note "Cash Salary Applicant" rather than hard rejection. | **HIGH** |
| **OQ-06** | Property Title | **B-Khata & DC-Converted Property Qualification**<br>Are non-E-Khata or B-Khata residential properties eligible for mortgage financing under any partner NBFC? | Home loan property checklist rules strictly specify E-Khata/A-Khata. | If customer indicates B-Khata, route to `manual_review` and attach specific B-Khata lender review tag. | **HIGH** |
| **OQ-07** | Document Scoring | **Application of Document Importance Percentages**<br>How should document weighting/importance percentages (if specified by lenders) mathematically influence eligibility scoring? | No algorithm currently exists to weight a "70% critical" vs "30% optional" document into credit approval. | Treat documents as discrete binary flags (Mandatory vs Optional) for checklist generation until rubric is defined. | **MEDIUM** |
| **OQ-08** | Business Balance | **Sub-₹10 Lakh Sales Band ADB Confirmation**<br>Is the ₹70,000 Average Daily Balance requirement strictly mandated for lower-turnover businesses? | Ambiguity in partner lender risk appetite for micro-merchants. | Record claimed average balance; if $< ₹70,000$, flag as `needs_more_information` for manual officer review. | **MEDIUM** |

---

## 3. Escalation & Resolution Plan

1. **Stakeholder Alignment Meeting:** Convene product owner, credit risk officer, and partner lender representatives to review items `OQ-01` through `OQ-08`.
2. **Deterministic Configuration:** Once confirmed, all resolved thresholds will be codified in `configs/lending_policies.json` rather than hardcoded in application logic.
3. **Change Control:** Any change to screening thresholds will require regression testing against the deterministic test suite in `tests/unit/test_policy_engine.py`.
