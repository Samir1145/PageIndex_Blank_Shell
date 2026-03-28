"""
schema.py — IBC 2016 Resolution Plan Verification Models
========================================================
Pydantic models for verifying CIRP/Pre-Pack resolution plans against:
- Section 29A: Eligibility criteria
- Section 30: Mandatory contents
- Regulation 38: Resolution plan contents
- Section 53(1): Liquidation waterfall priority
"""

from pydantic import BaseModel, Field, field_validator
from typing import Literal, Optional, List
from enum import Enum


# ═══════════════════════════════════════════════════════════════════════════════
# CREDITOR CLASSIFICATIONS (IBC 2016 Section 53(1) waterfall)
# ═══════════════════════════════════════════════════════════════════════════════

class CreditorClass(str, Enum):
    """Creditor classification per IBC Section 53(1) waterfall."""
    INSOLVENCY_COSTS = "insolvency_costs"           # (a) Costs of insolvency + RP
    WORKMEN_24MONTHS = "workmen_24months"           # (b) Workmen dues (24 months)
    SECURED_CREDITOR_WORKMEN = "secured_workmen"  # Secured creditor where asset security < workmen dues
    EMPLOYEES_OTHER = "employees_other"             # (c) Employees other than workmen
    FINANCIAL_CREDITORS = "financial_creditors"     # (d) Financial creditors
    OPERATIONAL_CREDITORS = "operational_creditors" # (e) Operational creditors
    GOVERNMENT_DUES = "government_dues"           # (f) Central/State govt dues (2 years)
    OTHER_DEBTS = "other_debts"                     # (g) Any remaining debts
    EQUITY = "equity"                               # Shareholders (residual)


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 53(1) LIQUIDATION WATERFALL
# ═══════════════════════════════════════════════════════════════════════════════

class WaterfallStep(BaseModel):
    """One step in the Section 53(1) liquidation waterfall."""
    priority: int = Field(description="Priority order (1 = highest)")
    creditor_class: CreditorClass
    description: str = Field(description="Legal description of the class")
    time_limit: Optional[str] = Field(default=None, description="Time limit for dues (e.g., '24 months')")
    estimated_amount: Optional[float] = Field(default=None, description="Estimated amount due in liquidation")
    is_secured: bool = Field(default=False, description="Whether this step has secured preference")


class LiquidationWaterfall(BaseModel):
    """Complete Section 53(1) liquidation waterfall calculation."""
    corporate_debtor_name: str
    total_estimated_realization: float = Field(description="Total expected from liquidating assets")
    waterfall_steps: List[WaterfallStep]

    # Calculated distributions per class
    insolvency_costs_amount: float = 0
    workmen_24months_amount: float = 0
    secured_workmen_amount: float = 0
    employees_other_amount: float = 0
    financial_creditors_amount: float = 0
    operational_creditors_amount: float = 0
    government_dues_amount: float = 0
    other_debts_amount: float = 0
    residual: float = 0

    # Deficiency tracking
    deficiency_per_class: dict = Field(default_factory=dict, description="Shortfall per creditor class")


class CreditorClaim(BaseModel):
    """Individual creditor claim for waterfall calculation."""
    creditor_name: str
    creditor_class: CreditorClass
    claim_amount: float
    admitted_amount: Optional[float] = None
    is_secured: bool = False
    security_details: Optional[str] = None
    priority_within_class: int = 0


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 29A: ELIGIBILITY CRITERIA
# ═══════════════════════════════════════════════════════════════════════════════

class Section29ACheck(BaseModel):
    """Individual check for Section 29A disqualification."""
    criterion_code: str = Field(description="e.g., '29A(a)', '29A(b)(i)', etc.")
    description: str = Field(description="Full text of disqualification criterion")
    is_violated: bool = Field(description="True if applicant violates this criterion")
    evidence: Optional[str] = Field(default=None, description="Evidence from documents")
    confidence: Literal["high", "medium", "low"] = "medium"


class ApplicantProfile(BaseModel):
    """Resolution applicant profile extracted from documents."""
    applicant_name: str
    applicant_type: Literal["individual", "corporate", "LLP", "foreign", "other"]

    # Key eligibility fields
    is_undischarged_insolvent: Optional[bool] = None
    has_conviction_over_6_months: Optional[bool] = None
    is_wilful_defaulter: Optional[bool] = None
    has_npa_classification: Optional[bool] = None
    is_disqualified_director: Optional[bool] = None
    has_connected_person_status: Optional[bool] = None

    # Corporate specific
    has_fraudulent_preference_in_12_months: Optional[bool] = None
    has_property_seized_under_sarfaesi: Optional[bool] = None
    has_siphoned_off_funds: Optional[bool] = None
    has_mismanaged_affairs: Optional[bool] = None

    related_party_details: List[str] = Field(default_factory=list)


class Section29AReport(BaseModel):
    """Complete Section 29A eligibility verification report."""
    corporate_debtor_name: str
    applicant_name: str
    is_eligible: bool = Field(description="Overall eligibility - True if NO disqualifications found")

    individual_checks: List[Section29ACheck] = Field(
        default_factory=list,
        description="Each disqualification criterion check"
    )

    summary_disqualifications: List[str] = Field(
        default_factory=list,
        description="List of violated criterion codes"
    )

    red_flags: List[str] = Field(default_factory=list, description="Concerns requiring deeper review")

    confidence_score: int = Field(ge=0, le=100, description="Overall confidence in assessment")

    recommendation: Literal["eligible", "ineligible", "review_required"] = "review_required"


# ═══════════════════════════════════════════════════════════════════════════════
# REGULATION 38: MANDATORY CONTENTS OF RESOLUTION PLAN
# ═══════════════════════════════════════════════════════════════════════════════

class Reg38MandatoryContent(BaseModel):
    """Check for individual mandatory content requirement."""
    requirement_code: str = Field(description="e.g., '38(2)(a)', '38(2)(b)', etc.")
    requirement_name: str = Field(description="Short name of requirement")
    description: str = Field(description="Full regulatory text")
    is_present: bool = Field(description="Whether plan contains this requirement")
    plan_reference: Optional[str] = Field(description="Clause/reference in plan document")
    extracted_content: Optional[str] = Field(description="Actual text from plan")
    confidence: Literal["high", "medium", "low"] = "medium"
    notes: Optional[str] = Field(description="Any observations or concerns")


class ManagementChangeProposal(BaseModel):
    """Details of proposed management change (Reg 38 requirement)."""
    proposed_management: str
    is_change_proposed: bool = True
    new_promoters: List[str] = Field(default_factory=list)
    new_board_composition: Optional[str] = None
    existing_management_continuation: Optional[str] = None
    management_experience_details: Optional[str] = None


class PaymentProposal(BaseModel):
    """Payment proposal to a creditor class."""
    creditor_class: CreditorClass
    proposed_payment: float
    payment_percentage: float = Field(ge=0, le=100, description="% of admitted claim")
    payment_timeline: Optional[str] = None
    payment_method: Optional[str] = None  # cash, equity, debentures, etc.
    upfront_payment: Optional[float] = None
    deferred_payment: Optional[float] = None
    is_paid_in_full: bool = False

    # Comparison with liquidation
    liquidation_value: Optional[float] = None
    is_better_than_liquidation: Optional[bool] = None


class ImplementationTimeline(BaseModel):
    """Resolution plan implementation timeline."""
    total_duration_months: int
    key_milestones: List[dict] = Field(default_factory=list)
    has_regulatory_approvals: bool = False
    regulatory_approval_duration: Optional[int] = None
    buffer_period_included: Optional[bool] = None


class Reg38ComplianceReport(BaseModel):
    """Complete Regulation 38 compliance verification."""
    corporate_debtor_name: str
    resolution_applicant_name: str

    overall_compliance_score: int = Field(ge=0, le=100)

    mandatory_contents: List[Reg38MandatoryContent] = Field(
        default_factory=list,
        description="All Reg 38 mandatory content checks"
    )

    # Specific extracted details
    management_change: Optional[ManagementChangeProposal] = None
    payment_proposals: List[PaymentProposal] = Field(default_factory=list)
    implementation_timeline: Optional[ImplementationTimeline] = None
    source_of_funds: Optional[str] = None

    # Critical requirements
    has_management_change: bool = False
    has_implementation_timeline: bool = False
    has_source_of_funds: bool = False
    has_feasibility_assessment: bool = False

    # Payment requirements
    operational_creditors_payment_status: Literal["full", "partial_with_waiver", "partial", "none", "not_specified"] = "not_specified"
    financial_creditors_payment_status: Literal["better_than_liquidation", "equal_to_liquidation", "less_than_liquidation", "not_specified"] = "not_specified"

    missing_requirements: List[str] = Field(default_factory=list)
    critical_gaps: List[str] = Field(default_factory=list)

    recommendation: Literal["compliant", "non_compliant", "partial_compliant"] = "partial_compliant"


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 30: RESOLUTION PLAN REQUIREMENTS
# ═══════════════════════════════════════════════════════════════════════════════

class Section30Compliance(BaseModel):
    """Section 30 compliance checks (beyond Reg 38)."""
    corporate_debtor_name: str

    # S.30(2) - Binding nature
    binds_all_stakeholders: Optional[bool] = None

    # S.30(2)(a) - Financial creditors not worse off than liquidation
    fc_not_worse_off: Optional[bool] = None
    fc_liquidation_comparison: Optional[str] = None

    # S.30(2)(b) - Operational creditors paid in full (or waived)
    oc_paid_in_full: Optional[bool] = None
    oc_waiver_obtained: Optional[bool] = None
    oc_waiver_details: Optional[str] = None

    # S.30(2)(c) - Management change provisions comply
    management_change_compliant: Optional[bool] = None

    # S.30(2)(e) - Valuation fairness
    valuation_report_present: Optional[bool] = None
    valuation_fair: Optional[bool] = None
    valuer_independent: Optional[bool] = None

    compliance_issues: List[str] = Field(default_factory=list)


# ═══════════════════════════════════════════════════════════════════════════════
# REGULATION 39: INFORMATION MEMORANDUM
# ═══════════════════════════════════════════════════════════════════════════════

class InformationMemorandumExtract(BaseModel):
    """Key information extracted from Information Memorandum."""
    corporate_debtor_name: str
    cd_incorporation_details: Optional[str] = None
    cd_business_description: Optional[str] = None
    cd_financials_summary: Optional[str] = None

    # Assets
    asset_summary: Optional[str] = None
    encumbered_assets: List[dict] = Field(default_factory=list)
    unencumbered_assets: List[dict] = Field(default_factory=list)

    # Liabilities
    total_claims_amount: Optional[float] = None
    fc_claims: List[CreditorClaim] = Field(default_factory=list)
    oc_claims: List[CreditorClaim] = Field(default_factory=list)
    workmen_claims: List[CreditorClaim] = Field(default_factory=list)

    # Operational status
    is_going_concern: Optional[bool] = None
    operational_status: Optional[str] = None
    employee_count: Optional[int] = None

    # Litigation
    material_litigation: List[str] = Field(default_factory=list)

    # CIRP specific
    rp_name: Optional[str] = None
    coc_members: List[str] = Field(default_factory=list)
    cirp_commencement_date: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════════
# FINANCIAL ANALYSIS
# ═══════════════════════════════════════════════════════════════════════════════

class FinancialViabilityAssessment(BaseModel):
    """Financial viability assessment of resolution plan."""
    corporate_debtor_name: str

    # Plan financials
    total_plan_value: float
    upfront_component: Optional[float] = None
    deferred_component: Optional[float] = None
    equity_component: Optional[float] = None
    debt_component: Optional[float] = None

    # Comparison
    liquidation_value: Optional[float] = None
    plan_vs_liquidation_ratio: Optional[float] = None  # > 1 means plan is better

    # Creditor payouts
    total_admitted_claims: Optional[float] = None
    total_proposed_payout: float
    overall_haircut_percentage: Optional[float] = None

    # Class-wise comparison
    creditor_class_analysis: List[PaymentProposal] = Field(default_factory=list)

    # Feasibility
    implementation_feasible: Optional[bool] = None
    feasibility_concerns: List[str] = Field(default_factory=list)

    # Cash flow
    has_sufficient_cash_flow: Optional[bool] = None
    cash_flow_analysis: Optional[str] = None


# ═══════════════════════════════════════════════════════════════════════════════
# FINAL COMPLIANCE REPORT
# ═══════════════════════════════════════════════════════════════════════════════

class ComplianceObjection(BaseModel):
    """Individual objection in the final report."""
    regulation_reference: str = Field(description="e.g., 'Section 29A(a)', 'Reg 38(2)(b)'")
    severity: Literal["critical", "major", "minor", "observation"]
    title: str
    description: str
    plan_reference: Optional[str] = None
    suggested_fix: Optional[str] = None
    can_be_waived: bool = False


class ResolutionPlanVerificationReport(BaseModel):
    """Final comprehensive verification report."""

    # Matter identification
    corporate_debtor_name: str
    resolution_applicant_name: str
    insolvency_type: Literal["cirp", "pre_pack"]
    rp_name: Optional[str] = None
    report_date: str

    # Overall assessment
    is_section_29a_compliant: bool = False
    is_reg38_compliant: bool = False
    is_section_30_compliant: bool = False
    is_financially_viable: bool = False

    # Scores
    section_29a_score: int = Field(ge=0, le=100)
    reg38_compliance_score: int = Field(ge=0, le=100)
    section_30_compliance_score: int = Field(ge=0, le=100)
    financial_viability_score: int = Field(ge=0, le=100)
    overall_compliance_score: int = Field(ge=0, le=100)

    # Detailed reports
    section_29a_report: Optional[Section29AReport] = None
    reg38_report: Optional[Reg38ComplianceReport] = None
    section_30_report: Optional[Section30Compliance] = None
    financial_assessment: Optional[FinancialViabilityAssessment] = None
    liquidation_comparison: Optional[LiquidationWaterfall] = None

    # Objections
    critical_objections: List[ComplianceObjection] = Field(default_factory=list)
    major_objections: List[ComplianceObjection] = Field(default_factory=list)
    minor_objections: List[ComplianceObjection] = Field(default_factory=list)
    observations: List[ComplianceObjection] = Field(default_factory=list)

    # Final recommendation
    recommendation: Literal["approve", "approve_with_modifications", "reject", "incomplete"]
    recommendation_reasoning: str

    # Modification suggestions
    suggested_modifications: List[str] = Field(default_factory=list)

    # IP attestation placeholder
    ip_verification_status: Literal["pending", "verified", "modified"] = "pending"
    ip_notes: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "corporate_debtor_name": "ABC Pvt Ltd",
                "resolution_applicant_name": "XYZ Consortium",
                "insolvency_type": "cirp",
                "overall_compliance_score": 75,
                "recommendation": "approve_with_modifications"
            }
        }
