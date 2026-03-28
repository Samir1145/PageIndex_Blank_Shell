# Regulation 38 Compliance Agent — Task Template

## Input Documents

### Information Memorandum (IM)
```
{{information_memorandum_text}}
```

### Resolution Plan
```
{{resolution_plan_text}}
```

### Matter Details
- **Corporate Debtor Name**: {{corporate_debtor_name}}
- **Resolution Applicant**: {{resolution_applicant_name}}
- **Insolvency Type**: {{insolvency_type}}
- **RP Name**: {{rp_name}}

## Your Task

Verify that the resolution plan contains all mandatory contents as required by **Regulation 38** of the IBBI (Insolvency Resolution Process for Corporate Persons) Regulations, 2016.

For each requirement below, you must determine:
1. **Is it present?** — Does the plan explicitly address this requirement?
2. **Where?** — Page/section/clause reference
3. **Content Quality** — Is it detailed, clear, and compliant?
4. **Confidence Level** — How certain are you based on document evidence?

## Mandatory Contents Checklist

### 38(2)(a) — Implementation and Supervision
**Requirement**: How will the plan be implemented and supervised?

**Check for**:
- [ ] Governance structure post-implementation
- [ ] Supervision mechanism
- [ ] Implementation framework
- [ ] Monitoring and reporting structure

**Evidence Required**:
- Clear description of implementation process
- Supervision arrangement details

---

### 38(2)(b) — Management Change
**Requirement**: Details of management taking control

**Check for**:
- [ ] Are new promoters/management identified?
- [ ] Are their backgrounds and experience disclosed?
- [ ] Is shareholding pattern provided?
- [ ] Is Board composition specified?
- [ ] If no management change: Is justification provided?

**Evidence Required**:
- Names and details of proposed management
- Experience in similar businesses
- Ownership structure

**Critical**: Management change is central to resolution — must be clear.

---

### 38(2)(c) — Payment to Operational Creditors ⚠️ CRITICAL
**Requirement**: Payment to OCs within one year

**Check for**:
- [ ] Is payment amount specified (₹ amount or %)?
- [ ] Is payment timeline specified?
- [ ] Is it within 1 year of approval?
- [ ] Is payment method specified (cash/equity/debentures)?
- [ ] Is upfront vs. deferred breakup provided?
- [ ] **If partial payment**: Is OC consent/waiver mentioned?

**Evidence Required**:
- Exact payment amount
- Timeline (specific dates or "within X months from approval")
- Mode of payment
- Waiver/consent documentation if applicable

**Red Flags**:
- "Payment as per CoC decision" (too vague)
- Timeline beyond 1 year without waiver
- Equity-only payment (may not be acceptable)
- No mention of OC waiver for less than 100%

---

### 38(2)(d) — Payment to Financial Creditors
**Requirement**: Payment to FCs

**Check for**:
- [ ] Is payment amount specified?
- [ ] Is repayment schedule provided?
- [ ] Is interest rate specified (if applicable)?
- [ ] Are securities created?
- [ ] Is it ≥ liquidation value? (check against Section 30(2)(a))

**Evidence Required**:
- Detailed repayment schedule
- Interest terms
- Security details

---

### 38(2)(e) — Source of Funds
**Requirement**: Where is the money coming from?

**Check for**:
- [ ] Internal accruals (amount)?
- [ ] Fresh borrowings (source, amount)?
- [ ] Asset sales (which assets, expected realization)?
- [ ] Equity infusion (from whom, amount)?
- [ ] Any other sources?
- [ ] Are sources genuine and viable?

**Evidence Required**:
- Fund-wise breakdown
- Justification for each source
- Commitment letters (if mentioned)

---

### 38(2)(f) — Implementation Timeline
**Requirement**: Timeline with milestones

**Check for**:
- [ ] Is overall timeline specified?
- [ ] Are key milestones identified?
- [ ] Are dates/periods realistic?
- [ ] Are regulatory approval timelines included?
- [ ] Is there buffer for delays?
- [ ] Are contingency plans mentioned?

**Evidence Required**:
- Implementation schedule (Gantt chart or text)
- Key milestones with dates
- Regulatory approvals timeline

---

### 38(2)(g) — Capital Structure Changes
**Requirement**: Details of capital restructuring

**Check for**:
- [ ] Equity restructuring?
- [ ] Debt restructuring?
- [ ] Additional capital infusion?
- [ ] Convertible instruments?
- [ ] ESOPs?

**Evidence Required**:
- Pre and post restructuring capital structure
- Dilution impact on existing shareholders

---

### 38(2)(h) — Accounting and Reporting
**Requirement**: Accounting policies and reporting framework

**Check for**:
- [ ] Accounting standards to be followed?
- [ ] Audit arrangements?
- [ ] Reporting to CoC?
- [ ] Disclosures to stakeholders?

**Evidence Required**:
- Accounting policy statement
- Audit committee structure
- Reporting timelines

---

### 38(2)(i) — Feasibility Assessment
**Requirement**: How feasibility will be assessed

**Check for**:
- [ ] Financial projections (3-5 years)?
- [ ] Assumptions clearly stated?
- [ ] Sensitivity analysis?
- [ ] Viability certificate (if required)?
- [ ] Stress testing?

**Evidence Required**:
- Financial projections
- Key assumptions
- Sensitivity scenarios

**Red Flags**:
- Overly optimistic assumptions
- No sensitivity analysis
- Projections not linked to historical performance

---

### 38(2)(j) — Compliance Declaration
**Requirement**: Compliance with applicable laws

**Check for**:
- [ ] Declaration of IBC compliance?
- [ ] Regulatory clearances obtained/applied for?
- [ ] No legal violations?
- [ ] Approvals from sectoral regulators (if applicable)?

**Evidence Required**:
- Compliance certificate
- List of required approvals
- Status of each approval

---

### 38(2)(k) — Connected Persons
**Requirement**: Details of related parties

**Check for**:
- [ ] Related parties identified?
- [ ] Related party transactions disclosed?
- [ ] Arm's length pricing mentioned?
- [ ] Conflict of interest addressed?

**Evidence Required**:
- List of related parties
- Nature of transactions
- Pricing methodology

---

### Additional: Pre-Pack Requirements (if insolvency_type = "pre_pack")

For pre-packaged insolvency, check:

- [ ] Base resolution plan filed with application?
- [ ] CoC approval obtained before filing?
- [ ] Minimum 66% voting approval documented?
- [ ] Public announcement requirements met?
- [ ] Unrelated financial creditors consulted?

## Cross-Reference Analysis

Compare IM and Resolution Plan for **consistency**:

| Item | IM Value | Plan Value | Consistent? |
|------|----------|------------|-------------|
| Corporate Debtor Name | | | |
| Business Description | | | |
| Total Liabilities | | | |
| Asset Valuation | | | |
| Promoter Names | | | |

**Flag any discrepancies**.

## Output Format

Provide your analysis in the following JSON structure:

```json
{
  "corporate_debtor_name": "...",
  "resolution_applicant_name": "...",
  "overall_compliance_score": 75,
  "mandatory_contents": [
    {
      "requirement_code": "38(2)(a)",
      "requirement_name": "Implementation and Supervision",
      "description": "Full regulatory text...",
      "is_present": true,
      "plan_reference": "Section 4.2, Page 15",
      "extracted_content": "The plan will be implemented through...",
      "confidence": "high",
      "notes": "Well detailed with governance structure",
      "compliance_score": 9
    }
  ],
  "management_change": {
    "is_change_proposed": true,
    "new_promoters": ["Name 1", "Name 2"],
    "new_board_composition": "...",
    "management_experience_details": "..."
  },
  "payment_proposals": [
    {
      "creditor_class": "operational_creditors",
      "proposed_payment": 5000000,
      "payment_percentage": 100.0,
      "payment_timeline": "Within 6 months of approval",
      "is_paid_in_full": true
    }
  ],
  "implementation_timeline": {
    "total_duration_months": 24,
    "key_milestones": [...],
    "has_regulatory_approvals": true,
    "regulatory_approval_duration": 6
  },
  "has_management_change": true,
  "has_implementation_timeline": true,
  "has_source_of_funds": true,
  "has_feasibility_assessment": true,
  "operational_creditors_payment_status": "full",
  "financial_creditors_payment_status": "better_than_liquidation",
  "missing_requirements": ["list of codes missing"],
  "critical_gaps": ["list of critical issues"],
  "recommendation": "compliant"
}
```

## Scoring Guide

- **90-100**: Fully compliant, comprehensive, clear
- **75-89**: Compliant, minor gaps that can be addressed
- **50-74**: Partially compliant, needs significant work
- **25-49**: Seriously deficient, major gaps
- **0-24**: Non-compliant, essential elements missing

## Recommendation Guide

- **compliant**: Score ≥75, no critical gaps
- **partial_compliant**: Score 50-74, or minor critical gaps
- **non_compliant**: Score <50, or major critical gaps

---

Analyze thoroughly. The compliance determination affects whether the plan can proceed to CoC voting.
