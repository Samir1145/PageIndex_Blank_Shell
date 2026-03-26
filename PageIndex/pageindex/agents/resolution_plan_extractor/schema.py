"""resolution_plan_extractor/schema.py — Structured output for 3-pass Resolution Plan extraction."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field


# ── Pass 1: Identity & Plan Summary ──────────────────────────────────────────

class FundingSource(BaseModel):
    source: Optional[str] = Field(default=None, description="Description of the funding source.")
    amount_inr: Optional[float] = Field(default=None, description="Amount in INR (crores).")
    type: Optional[Literal["equity", "debt", "internal_accruals", "other"]] = Field(default=None)


class ResolutionApplicant(BaseModel):
    name: Optional[str] = Field(default=None, description="Full legal name of the resolution applicant.")
    entity_type: Optional[str] = Field(default=None, description="Company / Individual / Consortium / Trust.")
    cin_or_registration: Optional[str] = Field(default=None, description="CIN or registration number if stated.")
    promoters: list[str] = Field(default_factory=list, description="Names of promoters or key persons.")
    connected_persons: list[str] = Field(default_factory=list, description="Connected persons as defined under Section 29A.")
    funding_sources: list[FundingSource] = Field(default_factory=list)
    npa_flag: Optional[bool] = Field(default=None, description="True if applicant is mentioned as NPA account holder.")
    wilful_defaulter_flag: Optional[bool] = Field(default=None, description="True if applicant is mentioned as wilful defaulter.")
    section_29a_flags: list[str] = Field(default_factory=list, description="Any explicit Section 29A disqualification risks mentioned.")


class CorporateDebtor(BaseModel):
    name: Optional[str] = Field(default=None, description="Full legal name of the corporate debtor.")
    sector: Optional[str] = Field(default=None, description="Industry/sector (e.g. Infrastructure, Steel, Real Estate).")
    registered_office: Optional[str] = Field(default=None, description="Registered office address.")
    cin: Optional[str] = Field(default=None, description="Corporate Identification Number.")
    cirp_commencement_date: Optional[str] = Field(default=None, description="CIRP commencement date (ISO format).")
    rp_name: Optional[str] = Field(default=None, description="Name of the Resolution Professional.")
    rp_registration: Optional[str] = Field(default=None, description="IBBI registration number of the RP.")
    going_concern_value_inr: Optional[float] = Field(default=None, description="Going concern value in INR crores.")
    liquidation_value_inr: Optional[float] = Field(default=None, description="Liquidation value in INR crores as per Regulation 35.")
    total_admitted_claims_inr: Optional[float] = Field(default=None, description="Total admitted claims in INR crores.")


class DeferredPayment(BaseModel):
    year: Optional[int] = Field(default=None, description="Year of payment (1, 2, 3, ...).")
    amount_inr: Optional[float] = Field(default=None, description="Amount in INR crores.")
    description: Optional[str] = Field(default=None, description="Additional description of this tranche.")


class PlanSummary(BaseModel):
    total_plan_value_inr: Optional[float] = Field(default=None, description="Total plan consideration in INR crores.")
    upfront_payment_inr: Optional[float] = Field(default=None, description="Amount paid on plan approval / Day 1.")
    deferred_payments: list[DeferredPayment] = Field(default_factory=list, description="Year-wise deferred payment schedule.")
    implementation_timeline_months: Optional[int] = Field(default=None, description="Total implementation period in months.")
    long_stop_date: Optional[str] = Field(default=None, description="Longstop / outside date for implementation.")
    plan_as_going_concern: bool = Field(default=True, description="True if plan proposes to run CD as going concern.")


class ResolutionPlanIdentity(BaseModel):
    """Pass 1 output — Who is the applicant, what is the corporate debtor, and what is the headline offer."""
    applicant: ResolutionApplicant = Field(default_factory=ResolutionApplicant)
    corporate_debtor: CorporateDebtor = Field(default_factory=CorporateDebtor)
    plan_summary: PlanSummary = Field(default_factory=PlanSummary)


# ── Pass 2: Creditor Payments & Regulation 38 Compliance ─────────────────────

class CreditorClassPayment(BaseModel):
    creditor_class: Optional[Literal[
        "secured_fc", "unsecured_fc", "operational_creditors",
        "workmen_24months", "other_employees", "government_dues", "other"
    ]] = Field(default=None)
    creditor_names: list[str] = Field(default_factory=list, description="Specific creditor names if listed.")
    admitted_claim_inr: Optional[float] = Field(default=None, description="Total admitted claims for this class in INR crores.")
    plan_payment_inr: Optional[float] = Field(default=None, description="Total plan payment offered in INR crores.")
    haircut_pct: Optional[float] = Field(default=None, description="Haircut as percentage (0–100). 0 = full payment.")
    payment_timeline_months: Optional[int] = Field(default=None, description="Maximum months within which payment is due.")
    paid_upfront: bool = Field(default=False, description="True if this class is paid on Day 1.")
    security_offered: Optional[str] = Field(default=None, description="Security or guarantee offered to this class.")
    notes: Optional[str] = Field(default=None)


class Reg38Checklist(BaseModel):
    """Mandatory contents checklist per IBBI Regulation 38."""
    cirp_costs_paid_in_priority: Optional[bool] = Field(default=None, description="Plan provides for payment of CIRP costs as first priority.")
    oc_payment_gte_liquidation: Optional[bool] = Field(default=None, description="OC payment ≥ their entitlement in liquidation.")
    oc_payment_within_12_months: Optional[bool] = Field(default=None, description="Operational creditors paid within 12 months of plan approval.")
    workmen_full_payment: Optional[bool] = Field(default=None, description="Workmen dues (24 months) paid in full without haircut.")
    voting_rights_not_impaired: Optional[bool] = Field(default=None, description="Plan does not impair rights of dissenting creditors to vote.")
    management_structure_specified: Optional[bool] = Field(default=None, description="Post-resolution management structure explicitly specified.")
    implementation_schedule_present: Optional[bool] = Field(default=None, description="Detailed implementation schedule with milestones present.")
    funding_sources_identified: Optional[bool] = Field(default=None, description="Specific sources of each fund tranche identified.")
    security_or_guarantee_offered: Optional[bool] = Field(default=None, description="Security interest or guarantee provided to creditors.")
    conditions_precedent_listed: Optional[bool] = Field(default=None, description="All conditions precedent explicitly listed with long-stop date.")
    notes: Optional[str] = Field(default=None, description="Any reg38 concerns or gaps observed.")


class ConditionPrecedent(BaseModel):
    condition: str = Field(description="Description of the condition.")
    regulatory_body: Optional[str] = Field(default=None, description="Approving authority (CCI, SEBI, RBI, NCLT, sector regulator).")
    estimated_timeline: Optional[str] = Field(default=None, description="Estimated time to satisfy this condition.")


class ResolutionPlanCompliance(BaseModel):
    """Pass 2 output — Creditor-class payments and Regulation 38 mandatory content check."""
    creditor_payments: list[CreditorClassPayment] = Field(default_factory=list)
    reg38_checklist: Reg38Checklist = Field(default_factory=Reg38Checklist)
    conditions_precedent: list[ConditionPrecedent] = Field(default_factory=list)


# ── Pass 3: Financial Viability & Section 53 ─────────────────────────────────

class Section53Comparison(BaseModel):
    creditor_class: str = Field(description="Creditor class name.")
    liquidation_estimate_inr: Optional[float] = Field(default=None, description="Estimated liquidation recovery in INR crores.")
    plan_payment_inr: Optional[float] = Field(default=None, description="Plan payment in INR crores.")
    better_than_liquidation: Optional[bool] = Field(default=None, description="True if plan payment > liquidation estimate.")
    notes: Optional[str] = Field(default=None)


class NpvAnalysis(BaseModel):
    discount_rate_pct: Optional[float] = Field(default=None, description="Discount rate used (if stated).")
    npv_total_inr: Optional[float] = Field(default=None, description="NPV of total plan payments in INR crores.")
    methodology: Optional[str] = Field(default=None, description="How NPV was calculated or stated in the plan.")
    meets_liquidation_on_npv: Optional[bool] = Field(default=None, description="True if NPV of plan ≥ liquidation value.")
    notes: Optional[str] = Field(default=None)


class BusinessPlan(BaseModel):
    revenue_projection_year1_inr: Optional[float] = Field(default=None, description="Year 1 revenue projection in INR crores.")
    revenue_projection_year3_inr: Optional[float] = Field(default=None, description="Year 3 revenue projection in INR crores.")
    ebitda_target_year1_inr: Optional[float] = Field(default=None, description="Year 1 EBITDA target in INR crores.")
    capex_commitments_inr: Optional[float] = Field(default=None, description="Total capex committed in INR crores.")
    employment_retention_pct: Optional[float] = Field(default=None, description="% of existing employees to be retained.")
    key_operational_changes: list[str] = Field(default_factory=list, description="Major operational restructuring commitments.")


class ViabilityAssessment(BaseModel):
    assessment: Optional[Literal["viable", "marginal", "non_viable", "insufficient_data"]] = Field(
        default=None, description="Overall viability of the resolution plan."
    )
    rationale: Optional[str] = Field(default=None, description="Reasoning for the viability assessment.")
    key_risks: list[str] = Field(default_factory=list, description="Top risks to successful implementation.")


class ResolutionPlanViability(BaseModel):
    """Pass 3 output — Financial analysis, Section 53 waterfall comparison, and viability assessment."""
    section_53_comparison: list[Section53Comparison] = Field(default_factory=list)
    npv_analysis: NpvAnalysis = Field(default_factory=NpvAnalysis)
    business_plan: BusinessPlan = Field(default_factory=BusinessPlan)
    viability_assessment: ViabilityAssessment = Field(default_factory=ViabilityAssessment)
    additional_red_flags: list[str] = Field(default_factory=list, description="Any other red flags not captured above.")


# ── Combined output ───────────────────────────────────────────────────────────

class ResolutionPlanOutput(BaseModel):
    """Full 3-pass extraction of an IBC Resolution Plan."""
    identity: ResolutionPlanIdentity = Field(default_factory=ResolutionPlanIdentity)
    compliance: ResolutionPlanCompliance = Field(default_factory=ResolutionPlanCompliance)
    viability: ResolutionPlanViability = Field(default_factory=ResolutionPlanViability)
