"""resolution_plan_extractor/agent.py — 3-pass IBC Resolution Plan extractor."""
from __future__ import annotations
import json
import logging
from .schema import (
    ResolutionPlanIdentity,
    ResolutionPlanCompliance,
    ResolutionPlanViability,
    ResolutionPlanOutput,
)
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)

# ── Prompts ───────────────────────────────────────────────────────────────────

_PASS1_PROMPT = """\
You are an expert in Indian Insolvency and Bankruptcy Code (IBC) 2016 proceedings.

Extract the following from this Resolution Plan document. If a field is not present or cannot be determined, leave it null. Do not invent details not explicitly stated.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS 1 — IDENTITY & PLAN SUMMARY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**applicant** (Resolution Applicant):
- name, entity_type (Company/Individual/Consortium/Trust), cin_or_registration
- promoters: list of promoter/key person names
- connected_persons: persons connected to applicant under Section 29A
- funding_sources: each source of funds with amount_inr (crores) and type (equity/debt/internal_accruals/other)
- npa_flag: true ONLY if applicant is explicitly identified as NPA account holder
- wilful_defaulter_flag: true ONLY if applicant is explicitly identified as wilful defaulter
- section_29a_flags: any explicit disqualification risks mentioned (e.g. "Promoter of NPA", "Related party of CD")

**corporate_debtor**:
- name, sector, registered_office, cin
- cirp_commencement_date (ISO date format), rp_name, rp_registration
- going_concern_value_inr (crores), liquidation_value_inr (crores), total_admitted_claims_inr (crores)

**plan_summary**:
- total_plan_value_inr (crores): total consideration offered
- upfront_payment_inr (crores): amount paid on Day 1 / plan approval
- deferred_payments: year-wise schedule [{year, amount_inr, description}]
- implementation_timeline_months, long_stop_date (ISO date)
- plan_as_going_concern: true if CD continues operations post-resolution

## Document Text

{doc_text}"""

_PASS2_PROMPT = """\
You are an expert in Indian Insolvency and Bankruptcy Code (IBC) 2016 proceedings.

Extract the following from this Resolution Plan document. Focus on creditor payments and regulatory compliance. If a field is not determinable, leave it null.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS 2 — CREDITOR PAYMENTS & REG 38 COMPLIANCE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**creditor_payments** — for each creditor class present in the plan:
  - creditor_class: one of [secured_fc, unsecured_fc, operational_creditors, workmen_24months, other_employees, government_dues, other]
  - creditor_names: specific creditor names if listed
  - admitted_claim_inr (crores), plan_payment_inr (crores)
  - haircut_pct: computed as (1 - plan_payment/admitted_claim) × 100; 0 = full payment
  - payment_timeline_months: how many months from approval date
  - paid_upfront: true if this class is paid on Day 1
  - security_offered: any security/guarantee offered to this class
  - notes: any special conditions for this class

**reg38_checklist** — assess each item as true/false/null (null = cannot determine):
  - cirp_costs_paid_in_priority: Plan explicitly provides CIRP resolution costs as first priority
  - oc_payment_gte_liquidation: Operational creditor payment ≥ their liquidation entitlement
  - oc_payment_within_12_months: All OCs paid within 12 months of plan approval
  - workmen_full_payment: Workmen dues (24 months wages) paid in full, no haircut
  - voting_rights_not_impaired: No provision that impairs dissenting creditors' voting rights
  - management_structure_specified: Post-resolution board/management structure explicitly stated
  - implementation_schedule_present: Detailed milestone schedule included
  - funding_sources_identified: Each tranche of funding explicitly linked to a source
  - security_or_guarantee_offered: Security interest or guarantee provided
  - conditions_precedent_listed: All CPs listed with a long-stop date
  - notes: Any specific Regulation 38 gaps or concerns

**conditions_precedent** — for each condition:
  - condition: description
  - regulatory_body: approving authority (CCI, SEBI, RBI, NCLT, sector regulator, etc.)
  - estimated_timeline: time to satisfy

## Document Text

{doc_text}"""

_PASS3_PROMPT = """\
You are an expert in Indian Insolvency and Bankruptcy Code (IBC) 2016 proceedings, specialising in financial viability analysis.

Analyse this Resolution Plan and provide:

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PASS 3 — FINANCIAL VIABILITY & SECTION 53 ANALYSIS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

**section_53_comparison** — for each creditor class, compare plan payment vs estimated liquidation recovery:
  - creditor_class: name
  - liquidation_estimate_inr (crores): from Regulation 35 valuation if stated, else estimate using Section 53 priority
  - plan_payment_inr (crores): from plan
  - better_than_liquidation: true if plan_payment > liquidation_estimate
  - notes: any basis for the estimate

**npv_analysis**:
  - discount_rate_pct: if the plan states an NPV discount rate
  - npv_total_inr (crores): NPV of all plan payments if calculable
  - methodology: how NPV is stated or computed in the plan
  - meets_liquidation_on_npv: true if NPV of plan ≥ liquidation value
  - notes

**business_plan**:
  - revenue_projection_year1_inr, revenue_projection_year3_inr (crores)
  - ebitda_target_year1_inr (crores)
  - capex_commitments_inr (crores)
  - employment_retention_pct: % employees retained
  - key_operational_changes: list of major restructuring steps

**viability_assessment**:
  - assessment: viable / marginal / non_viable / insufficient_data
    - viable: plan > liquidation value, Reg 38 broadly compliant, realistic business plan
    - marginal: meets minimum thresholds but with material risks
    - non_viable: below liquidation for a class, major Reg 38 failures, unrealistic projections
    - insufficient_data: cannot assess due to missing information
  - rationale: 2-3 sentence explanation
  - key_risks: list of top implementation/financial risks

**additional_red_flags**: any other legal, financial, or procedural red flags not covered above

## Identity & Compliance Summary (from prior passes)
{prior_context}

## Document Text

{doc_text}"""


# ── Agent ─────────────────────────────────────────────────────────────────────

def run_resolution_plan_extractor(model: str, document_text: str) -> ResolutionPlanOutput:
    """
    3-pass extraction of an IBC Resolution Plan.

    Pass 1 (fast):     Identity — applicant, corporate debtor, plan summary
    Pass 2 (balanced): Compliance — creditor payments, Reg 38 checklist, CPs
    Pass 3 (powerful): Viability — Section 53 comparison, NPV, business plan, red flags

    Args:
        model:         LiteLLM model string (tier selection applied per pass)
        document_text: Full plain-text content of the resolution plan

    Returns:
        ResolutionPlanOutput
    """
    fast_model     = _resolve_model("fast",     model)
    balanced_model = _resolve_model("balanced", model)
    powerful_model = _resolve_model("powerful", model)

    truncated = _truncate_doc(document_text, fast_model)
    log.info("Resolution Plan Extractor | text_len=%d | truncated_len=%d", len(document_text), len(truncated))

    # ── Pass 1: Identity ─────────────────────────────────────────────────────
    log.info("Pass 1/3 — Identity & Plan Summary (fast model: %s)", fast_model)
    identity = _chat(
        fast_model,
        _PASS1_PROMPT.format(doc_text=truncated),
        ResolutionPlanIdentity,
        temperature=0,
        _label="rp_extractor_pass1",
    )
    log.info(
        "Pass 1 done | applicant=%s | cd=%s | plan_value=%.1f Cr",
        identity.applicant.name or "?",
        identity.corporate_debtor.name or "?",
        identity.plan_summary.total_plan_value_inr or 0,
    )

    # ── Pass 2: Compliance ───────────────────────────────────────────────────
    log.info("Pass 2/3 — Creditor Payments & Reg 38 (balanced model: %s)", balanced_model)
    compliance = _chat(
        balanced_model,
        _PASS2_PROMPT.format(doc_text=truncated),
        ResolutionPlanCompliance,
        temperature=0,
        _label="rp_extractor_pass2",
    )
    log.info(
        "Pass 2 done | creditor_classes=%d | conditions_precedent=%d",
        len(compliance.creditor_payments),
        len(compliance.conditions_precedent),
    )

    # ── Pass 3: Viability (with prior context injected) ───────────────────────
    log.info("Pass 3/3 — Financial Viability & Section 53 (powerful model: %s)", powerful_model)
    prior_context = json.dumps({
        "applicant":       identity.applicant.model_dump(),
        "corporate_debtor": identity.corporate_debtor.model_dump(),
        "plan_summary":    identity.plan_summary.model_dump(),
        "creditor_payments": [cp.model_dump() for cp in compliance.creditor_payments],
        "reg38_checklist": compliance.reg38_checklist.model_dump(),
    }, indent=2)

    viability = _chat(
        powerful_model,
        _PASS3_PROMPT.format(doc_text=truncated, prior_context=prior_context),
        ResolutionPlanViability,
        temperature=0,
        _label="rp_extractor_pass3",
    )
    log.info(
        "Pass 3 done | s53_classes=%d | viability=%s | red_flags=%d",
        len(viability.section_53_comparison),
        viability.viability_assessment.assessment or "?",
        len(viability.additional_red_flags),
    )

    return ResolutionPlanOutput(
        identity=identity,
        compliance=compliance,
        viability=viability,
    )
