# Financial Stress-Test Agent — Task Template

## Input Data

### Corporate Debtor Profile
- **Name**: {{corporate_debtor_name}}
- **Insolvency Type**: {{insolvency_type}}
- **Resolution Applicant**: {{resolution_applicant_name}}

### Liquidation Waterfall Calculation
```json
{{liquidation_waterfall_json}}
```

### Resolution Plan Payment Proposals
```json
{{payment_proposals_json}}
```

### Resolution Plan Financials
```
{{resolution_plan_text}}
```

### Total Claims Data
- Financial Creditors (Secured): {{fc_secured_claims}}
- Financial Creditors (Unsecured): {{fc_unsecured_claims}}
- Operational Creditors: {{oc_claims}}
- Workmen Dues: {{workmen_claims}}
- Government Dues: {{govt_claims}}
- **Total Admitted Claims**: {{total_claims}}

### Key Plan Metrics
- **Total Plan Value**: {{plan_total_value}}
- **Liquidation Value**: {{liquidation_value}}
- **Implementation Timeline**: {{implementation_months}} months

## Your Task

Perform a comprehensive financial stress-test of the resolution plan by comparing it against the Section 53(1) liquidation waterfall.

## Analysis Requirements

### Part 1: Plan vs. Liquidation Comparison

For EACH creditor class in the waterfall, calculate:

| Creditor Class | Liquidation Value (LV) | Plan Value (PV) | Difference | Ratio (PV/LV) | Better? |
|----------------|------------------------|-----------------|------------|---------------|---------|
| Insolvency Costs | | | | | |
| Workmen (24 months) | | | | | |
| Secured Creditors | | | | | |
| Employees (Other) | | | | | |
| Financial Creditors | | | | | |
| Operational Creditors | | | | | |
| Government Dues | | | | | |
| Other Debts | | | | | |
| **TOTAL** | | | | | |

**Rules**:
- Ratio ≥ 1.0: Plan is better ✓
- Ratio < 1.0: Plan is worse ✗ (requires creditor consent)

**Critical**: Section 30(2)(a) requires FCs not be worse off than liquidation.

### Part 2: Haircut Analysis

Calculate haircut percentages:

```
Haircut % = (Admitted Claim - Plan Payout) / Admitted Claim × 100
```

For each creditor class:
- **Admitted Claim**: Total claims in this class
- **Plan Payout**: Amount offered in resolution plan
- **Haircut %**: (Admitted - Payout) / Admitted × 100

**Special Attention**: Operational Creditors
- If haircut > 0%, check for documented consent
- If no consent, flag as Section 30(2)(b) violation

### Part 3: Financial Feasibility Assessment

Review the plan's financial projections:

#### Revenue Assumptions
- [ ] Are revenue projections realistic?
- [ ] Compare to historical performance
- [ ] Check growth rates (caution if >20% annually)
- [ ] Market share assumptions reasonable?

#### Cost Structure
- [ ] Fixed vs variable cost split provided?
- [ ] Cost reduction targets achievable?
- [ ] Synergies from new management quantified?
- [ ] Inflation adjustments included?

#### Cash Flow Matching
Sources of Funds:
| Source | Amount | Timing | Certainty |
|--------|--------|--------|-----------|
| Internal Accruals | | | |
| Fresh Borrowings | | | |
| Asset Sales | | | |
| Equity Infusion | | | |
| Other | | | |
| **TOTAL SOURCES** | | | |

Uses of Funds:
| Use | Amount | Timing | Priority |
|-----|--------|--------|----------|
| Creditor Payments | | | |
| Working Capital | | | |
| Capex | | | |
| Debt Service | | | |
| Other | | | |
| **TOTAL USES** | | | |

**Check**: Do sources match uses? Is timing aligned?

#### Key Financial Ratios
Calculate (if data available):
- **Debt Service Coverage Ratio (DSCR)**: Net Operating Income / Total Debt Service
  - Threshold: > 1.2x
- **Debt/Equity Ratio**: Total Debt / Total Equity
  - Threshold: < 2.0x
- **Interest Coverage**: EBIT / Interest Expense
  - Threshold: > 2.0x
- **Current Ratio**: Current Assets / Current Liabilities
  - Threshold: > 1.0x

### Part 4: Sensitivity Analysis

Test plan viability under stressed scenarios:

**Scenario 1: Base Case**
- Plan assumptions as stated

**Scenario 2: Downside (-10% Revenue)**
- Revenue reduced by 10%
- Costs increased by 5%
- Can plan still pay creditors?

**Scenario 3: Severe (-20% Revenue)**
- Revenue reduced by 20%
- Costs increased by 10%
- Interest rates +200 bps
- Can plan still pay creditors?

**Scenario 4: Regulatory Delay (+6 months)**
- Implementation delayed by 6 months
- Additional carrying costs
- Working capital pressure

For each scenario, determine:
- Revised cash available for creditors
- Can all creditors still be paid?
- Is business still viable?

### Part 5: Implementation Risk Assessment

Identify and assess:

| Risk Category | Risk Description | Likelihood | Impact | Mitigation |
|---------------|------------------|------------|--------|------------|
| Market Risk | | | | |
| Operational Risk | | | | |
| Regulatory Risk | | | | |
| Financial Risk | | | | |
| Legal Risk | | | | |

**Risk Matrix**:
- High Likelihood + High Impact = Critical Risk
- Medium+ Likelihood + High Impact = Serious Risk
- Other combinations = Manageable Risk

### Part 6: Critical Evaluation

Answer these critical questions:

1. **Is the plan value > liquidation value?**
   - Plan Total: ₹{{plan_total_value}}
   - Liquidation Total: ₹{{liquidation_value}}
   - Difference: ₹{{plan_total_value - liquidation_value}}
   - **Verdict**: ✓ Pass / ✗ Fail

2. **Are FCs not worse off than liquidation?**
   - FC Liquidation Value: ₹{{fc_liquidation_value}}
   - FC Plan Value: ₹{{fc_plan_value}}
   - Difference: ₹{{fc_plan_value - fc_liquidation_value}}
   - **Verdict**: ✓ Pass / ✗ Fail (requires 66% FC voting approval if fail)

3. **Are OCs paid in full or consent obtained?**
   - OC Admitted Claims: ₹{{oc_claims}}
   - OC Plan Payout: ₹{{oc_plan_value}}
   - Haircut: {{oc_haircut}}%
   - **Verdict**: ✓ Pass / ✗ Fail (unless consent documented)

4. **Are sources of funds genuine?**
   - Commitment letters available?
   - Bank guarantees provided?
   - Track record of fund providers?
   - **Verdict**: ✓ Pass / ⚠️ Concern / ✗ Fail

5. **Is timeline realistic?**
   - Implementation period: {{implementation_months}} months
   - Regulatory approvals factored?
   - Working capital bridge covered?
   - **Verdict**: ✓ Realistic / ⚠️ Tight / ✗ Unrealistic

6. **Is management credible?**
   - Track record in similar businesses?
   - Financial backing demonstrated?
   - Relevant industry experience?
   - **Verdict**: ✓ Credible / ⚠️ Unknown / ✗ Not Credible

## Output Format

Provide your analysis in the following JSON structure:

```json
{
  "corporate_debtor_name": "...",
  "total_plan_value": 100000000,
  "liquidation_value": 80000000,
  "plan_vs_liquidation_ratio": 1.25,
  "plan_is_better": true,

  "creditor_class_analysis": [
    {
      "creditor_class": "financial_creditors",
      "admitted_claims": 50000000,
      "proposed_payment": 45000000,
      "payment_percentage": 90.0,
      "liquidation_value": 40000000,
      "is_better_than_liquidation": true,
      "difference": 5000000,
      "haircut": 10.0
    }
  ],

  "total_admitted_claims": 150000000,
  "total_proposed_payout": 100000000,
  "overall_haircut_percentage": 33.33,

  "financial_ratios": {
    "dscr": 1.5,
    "debt_equity": 1.8,
    "interest_coverage": 2.5,
    "current_ratio": 1.2
  },

  "sensitivity_analysis": {
    "base_case": {"viable": true, "notes": "..."},
    "downside_case": {"viable": true, "notes": "..."},
    "severe_case": {"viable": false, "notes": "..."},
    "regulatory_delay": {"viable": true, "notes": "..."}
  },

  "implementation_risks": [
    {
      "category": "market",
      "description": "Demand may be lower than projected",
      "likelihood": "medium",
      "impact": "high",
      "severity": "serious"
    }
  ],

  "critical_findings": [
    "Plan value exceeds liquidation by 25%",
    "FCs receive 12.5% more than liquidation",
    "OCs receive 100% - full payment",
    "Implementation timeline tight but achievable"
  ],

  "red_flags": [],
  "feasibility_concerns": ["Any concerns here"],

  "implementation_feasible": true,
  "has_sufficient_cash_flow": true,
  "cash_flow_analysis": "Sources match uses with 15% buffer...",

  "financial_viability_score": 78,
  "recommendation": "financially_viable"
}
```

## Scoring Guide

**Financial Viability Score (0-100)**:

| Aspect | Weight | Scoring Criteria |
|--------|--------|------------------|
| Plan vs Liquidation | 30% | Ratio >1.2 = 10, >1.0 = 7-9, <1.0 = 0-6 |
| Cash Flow Feasibility | 25% | Strong match = 10, minor gaps = 7-9, major gaps = 0-6 |
| Sensitivity Robustness | 20% | Survives all scenarios = 10, fails 1 = 7-9, fails 2+ = 0-6 |
| Implementation Risk | 15% | Low risk = 10, medium = 5-9, high = 0-4 |
| Management Credibility | 10% | Proven = 10, some track record = 5-9, unknown = 0-4 |

**Overall Score** = Weighted average

**Recommendation**:
- `financially_viable`: Score ≥70, no critical failures
- `conditionally_viable`: Score 50-69, or minor critical issues
- `not_viable`: Score <50, or major critical issues

---

Analyze rigorously. The financial viability determination is crucial for IP recommendation to CoC.
