# Contract Analysis Domain - Pydantic Models
# Data structures for contract extraction, analysis, and drafting workflows

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import date, datetime
from enum import Enum

# ============================================
# ENUMS
# ============================================

class SeverityLevel(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"

class RiskCategory(str, Enum):
    FINANCIAL = "Financial"
    LEGAL = "Legal"
    OPERATIONAL = "Operational"
    STRATEGIC = "Strategic"
    COMPLIANCE = "Compliance"

class DateType(str, Enum):
    EFFECTIVE = "Effective Date"
    EXPIRATION = "Expiration Date"
    RENEWAL = "Renewal Date"
    TERMINATION = "Termination Date"
    NOTICE = "Notice Deadline"
    PAYMENT = "Payment Deadline"
    COMPLIANCE = "Compliance Deadline"
    MILESTONE = "Milestone Date"
    OTHER = "Other"

class Significance(str, Enum):
    CRITICAL = "Critical"
    HIGH = "High"
    MEDIUM = "Medium"
    LOW = "Low"

class ReviewStatus(str, Enum):
    NOT_STARTED = "Not Started"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"
    BLOCKED = "Blocked"

# ============================================
# EXTRACTION MODELS
# ============================================

class ContractDate(BaseModel):
    """Represents a critical date or deadline in a contract"""
    date: Optional[date] = Field(None, description="The actual date")
    date_string: str = Field(..., description="Original date string as appears in contract")
    date_type: DateType = Field(..., description="Category of date")
    description: str = Field(..., description="What this date represents")
    clause_reference: str = Field(..., description="Section/clause where date appears")
    impact: str = Field(..., description="Business impact of this date")
    renewal_terms: Optional[str] = Field(None, description="Renewal or extension terms")
    notice_required: Optional[str] = Field(None, description="Notice requirement if any")

class ExtractedDates(BaseModel):
    """Extracted dates and deadlines from a contract"""
    contract_id: str = Field(..., description="ID of the contract")
    contract_name: str = Field(..., description="Name of the contract")
    extraction_timestamp: datetime = Field(default_factory=datetime.now)

    critical_dates: List[ContractDate] = Field(default_factory=list, description="Key dates")
    deadlines: List[ContractDate] = Field(default_factory=list, description="Action deadlines")
    renewal_dates: List[ContractDate] = Field(default_factory=list, description="Renewal periods")

    summary: str = Field(..., description="Natural language summary of key dates")
    calendar_alerts: List[str] = Field(default_factory=list, description="Recommended calendar reminders")

    total_dates_found: int = Field(..., description="Total number of dates extracted")

class CommercialTerm(BaseModel):
    """A single commercial term extracted from a contract"""
    term_name: str = Field(..., description="Name of the term (e.g., 'Monthly Fee')")
    term_value: str = Field(..., description="The value or amount")
    unit: Optional[str] = Field(None, description="Unit of measurement if applicable")
    clause_reference: str = Field(..., description="Section where term appears")
    conditions: Optional[str] = Field(None, description="Any conditions or qualifications")
    effective_date: Optional[date] = Field(None, description="When this term takes effect")
    renewal_terms: Optional[str] = Field(None, description="How term adjusts over time")
    escalation: Optional[str] = Field(None, description="Any escalation clauses")

class CommercialTerms(BaseModel):
    """All commercial terms extracted from a contract"""
    contract_id: str = Field(..., description="ID of the contract")
    contract_name: str = Field(..., description="Name of the contract")
    extraction_timestamp: datetime = Field(default_factory=datetime.now)

    terms: List[CommercialTerm] = Field(default_factory=list, description="Extracted commercial terms")
    summary_table: str = Field(..., description="Markdown-formatted summary table")

    key_financial_terms: List[str] = Field(default_factory=list, description="Pricing and payment terms")
    key_operational_terms: List[str] = Field(default_factory=list, description="SLA and performance terms")

    total_terms_found: int = Field(..., description="Total number of terms extracted")

class LegalTerm(BaseModel):
    """A single legal or structural term from a contract"""
    term_category: str = Field(..., description="Category (e.g., Governing Law, Indemnification)")
    term_description: str = Field(..., description="What the term provides or requires")
    clause_reference: str = Field(..., description="Section reference")
    full_text: str = Field(..., description="Full text of the clause")
    implications: str = Field(..., description="Legal or business implications")
    risk_level: Optional[SeverityLevel] = Field(None, description="Associated risk if any")

class LegalTerms(BaseModel):
    """All legal/structural terms extracted from a contract"""
    contract_id: str = Field(..., description="ID of the contract")
    contract_name: str = Field(..., description="Name of the contract")
    extraction_timestamp: datetime = Field(default_factory=datetime.now)

    governing_law: Optional[str] = Field(None, description="Jurisdiction and governing law")
    dispute_resolution: Optional[str] = Field(None, description="How disputes are resolved")
    termination_rights: Optional[str] = Field(None, description="Who can terminate and how")
    indemnification: Optional[str] = Field(None, description="Indemnification obligations")
    liability_cap: Optional[str] = Field(None, description="Limitation of liability clause")
    confidentiality: Optional[str] = Field(None, description="Confidentiality obligations")
    ip_ownership: Optional[str] = Field(None, description="Intellectual property terms")
    non_compete: Optional[str] = Field(None, description="Non-compete/non-solicitation clauses")

    all_terms: List[LegalTerm] = Field(default_factory=list, description="Comprehensive list of legal terms")
    total_terms_found: int = Field(..., description="Total number of terms extracted")

# ============================================
# RISK ASSESSMENT MODELS
# ============================================

class IdentifiedRisk(BaseModel):
    """A single risk identified in a contract"""
    risk_id: str = Field(..., description="Unique risk identifier (e.g., R001)")
    description: str = Field(..., description="Description of the risk")
    category: RiskCategory = Field(..., description="Category of risk")
    severity: SeverityLevel = Field(..., description="Severity level")
    clause_reference: str = Field(..., description="Which clause/section")
    financial_impact: Optional[str] = Field(None, description="Estimated financial impact")
    business_impact: str = Field(..., description="Impact to business operations")
    mitigation: str = Field(..., description="Recommended mitigation approach")
    acceptance_threshold: Optional[str] = Field(None, description="Under what conditions can this be accepted")
    similar_issues_noted: int = Field(default=0, description="How many similar risks elsewhere in contract")

class RiskAssessment(BaseModel):
    """Complete risk assessment of a contract"""
    contract_id: str = Field(..., description="ID of the contract")
    contract_name: str = Field(..., description="Name of the contract")
    assessment_timestamp: datetime = Field(default_factory=datetime.now)

    risks: List[IdentifiedRisk] = Field(default_factory=list, description="All identified risks")

    critical_count: int = Field(default=0, description="Number of critical risks")
    high_count: int = Field(default=0, description="Number of high risks")
    medium_count: int = Field(default=0, description="Number of medium risks")
    low_count: int = Field(default=0, description="Number of low risks")

    overall_risk_rating: SeverityLevel = Field(..., description="Overall contract risk level")
    risk_summary: str = Field(..., description="Executive summary of risks")

    highest_impact_risks: List[str] = Field(default_factory=list, description="Top 3 highest impact risks")
    recommended_actions: List[str] = Field(default_factory=list, description="Recommended next steps")

    assessment_confidence: float = Field(..., ge=0, le=1, description="Confidence level of assessment (0-1)")

# ============================================
# COMPARISON MODELS
# ============================================

class DocumentDifference(BaseModel):
    """A difference identified between two documents"""
    difference_id: str = Field(..., description="Unique ID (e.g., DIFF-001)")
    term_or_clause: str = Field(..., description="What term/clause differs")
    document_1_content: str = Field(..., description="Version 1 content")
    document_2_content: str = Field(..., description="Version 2 content")
    clause_references: List[str] = Field(default_factory=list, description="Where in each document")
    significance: Significance = Field(..., description="How significant is this change")
    impact_summary: str = Field(..., description="What business/legal impact this has")
    requires_discussion: bool = Field(default=False, description="Should this be escalated")

class DocumentComparison(BaseModel):
    """Comparison of multiple contract versions or documents"""
    document_ids: List[str] = Field(..., description="IDs of compared documents")
    document_names: List[str] = Field(..., description="Names of documents")
    comparison_timestamp: datetime = Field(default_factory=datetime.now)
    comparison_type: str = Field(..., description="Type: version_comparison, similar_docs, vs_term_sheet")

    differences: List[DocumentDifference] = Field(default_factory=list, description="All differences found")
    similarities: List[str] = Field(default_factory=list, description="Key similarities")

    critical_differences: List[str] = Field(default_factory=list, description="Critical/must-discuss changes")
    minor_differences: List[str] = Field(default_factory=list, description="Minor/clarification changes")

    total_differences: int = Field(..., description="Total number of differences")
    total_similarities: int = Field(..., description="Total matching terms")

    summary: str = Field(..., description="Executive summary of comparison")
    reconciliation_recommendations: List[str] = Field(default_factory=list, description="How to resolve differences")

# ============================================
# DEAL VERIFICATION MODELS
# ============================================

class TermVerification(BaseModel):
    """Verification of a single deal term"""
    term: str = Field(..., description="The term being verified")
    deal_terms_version: str = Field(..., description="What the deal terms say")
    final_agreement_version: str = Field(..., description="What the final agreement says")
    matches: bool = Field(..., description="Do they match?")
    discrepancy_type: Optional[str] = Field(None, description="If not matching: omitted/modified/added")
    risk_level: Optional[SeverityLevel] = Field(None, description="How critical is mismatch")
    action_required: str = Field(..., description="What action needed")
    clause_reference: Optional[str] = Field(None, description="Where in agreement")

class DealVerificationReport(BaseModel):
    """Report on how well agreement reflects deal terms"""
    deal_terms_id: str = Field(..., description="ID of deal terms document")
    deal_terms_name: str = Field(..., description="Name of deal terms (LOI, Term Sheet, etc.)")
    agreement_id: str = Field(..., description="ID of final agreement")
    agreement_name: str = Field(..., description="Name of agreement")
    verification_timestamp: datetime = Field(default_factory=datetime.now)

    verified_terms: List[TermVerification] = Field(default_factory=list, description="All term verifications")

    matching_count: int = Field(..., description="Number of matching terms")
    modified_count: int = Field(..., description="Number of modified terms")
    omitted_count: int = Field(..., description="Number of omitted terms")
    added_count: int = Field(..., description="Number of new terms added")

    verification_status: str = Field(..., description="APPROVED / REQUIRES_DISCUSSION / NOT_APPROVED")
    discrepancy_summary: str = Field(..., description="Summary of key mismatches")
    critical_issues: List[str] = Field(default_factory=list, description="Issues blocking approval")
    recommendations: List[str] = Field(default_factory=list, description="Recommended actions")

    ready_for_execution: bool = Field(..., description="Is agreement ready to sign?")

# ============================================
# DRAFTING MODELS
# ============================================

class AmendmentClause(BaseModel):
    """A clause to be added, modified, or deleted via amendment"""
    change_type: str = Field(..., description="ADD / MODIFY / DELETE / RESTATE")
    section_number: str = Field(..., description="Section number being amended")
    section_title: str = Field(..., description="Section title")
    original_text: Optional[str] = Field(None, description="Original text (if modifying or deleting)")
    new_text: Optional[str] = Field(None, description="New text (if adding or modifying)")
    effective_date: Optional[date] = Field(None, description="When amendment takes effect")
    rationale: str = Field(..., description="Why this change is being made")

class DraftedAmendment(BaseModel):
    """A drafted amendment to an existing agreement"""
    base_agreement_id: str = Field(..., description="ID of agreement being amended")
    base_agreement_name: str = Field(..., description="Name of base agreement")
    amendment_number: str = Field(..., description="Amendment number (e.g., Amendment No. 1)")
    draft_timestamp: datetime = Field(default_factory=datetime.now)

    amendment_clauses: List[AmendmentClause] = Field(default_factory=list, description="Clauses being changed")

    amendment_date: date = Field(..., description="Date of amendment")
    effective_date: date = Field(..., description="When amendment takes effect")

    formatted_amendment: str = Field(..., description="Fully formatted amendment document")
    marked_up_version: str = Field(..., description="Version with tracked changes/redlines")
    clean_version: str = Field(..., description="Clean version showing final result")

    summary: str = Field(..., description="Summary of changes made")
    total_changes: int = Field(..., description="Total number of changes")

    review_notes: Optional[str] = Field(None, description="Notes for legal review")
    suggested_edits: List[str] = Field(default_factory=list, description="Suggestions for improvement")

class DraftedAgreement(BaseModel):
    """A newly drafted agreement based on precedent and deal terms"""
    precedent_id: str = Field(..., description="ID of precedent document")
    precedent_name: str = Field(..., description="Name of precedent")
    agreement_type: str = Field(..., description="Type of agreement")
    draft_timestamp: datetime = Field(default_factory=datetime.now)

    parties: List[str] = Field(..., description="Parties to the agreement")
    effective_date: date = Field(..., description="Effective date")
    term_length: Optional[str] = Field(None, description="Initial term (e.g., 1 year)")

    full_agreement: str = Field(..., description="Complete drafted agreement")
    key_changes_from_precedent: List[str] = Field(default_factory=list, description="Main variations")

    summary: str = Field(..., description="Summary of agreement structure and terms")
    review_checklist: List[str] = Field(default_factory=list, description="Items to verify")

# ============================================
# CLOSING/CHECKLIST MODELS
# ============================================

class ClosingTask(BaseModel):
    """A single task on the closing checklist"""
    task_id: str = Field(..., description="Unique task ID (e.g., CL-001)")
    title: str = Field(..., description="Task title")
    description: str = Field(..., description="Detailed description")
    responsible_party: str = Field(..., description="Who is responsible")
    deadline: date = Field(..., description="When it's due")
    priority: str = Field(..., description="CRITICAL / HIGH / MEDIUM / LOW")
    dependencies: List[str] = Field(default_factory=list, description="Task IDs that must be completed first")
    estimated_hours: Optional[float] = Field(None, description="Estimated effort")
    status: ReviewStatus = Field(default=ReviewStatus.NOT_STARTED, description="Current status")
    notes: Optional[str] = Field(None, description="Additional notes")

class ClosingChecklist(BaseModel):
    """Complete transaction closing checklist"""
    deal_id: str = Field(..., description="ID of the deal/transaction")
    deal_name: str = Field(..., description="Name of transaction")
    deal_type: str = Field(..., description="Type: M&A, Real Estate, Financing, etc.")
    checklist_timestamp: datetime = Field(default_factory=datetime.now)

    closing_date: date = Field(..., description="Target closing date")

    tasks: List[ClosingTask] = Field(default_factory=list, description="All closing tasks")

    total_tasks: int = Field(..., description="Total number of tasks")
    critical_tasks: List[str] = Field(default_factory=list, description="Critical path tasks")

    task_summary: str = Field(..., description="Summary of task breakdown by party")
    critical_path: str = Field(..., description="Description of critical path and timeline")

    document_checklist: List[str] = Field(default_factory=list, description="Documents to execute/obtain")
    condition_checklist: List[str] = Field(default_factory=list, description="Conditions to satisfy")

    risk_flagged_items: List[str] = Field(default_factory=list, description="Items flagged as high-risk")

    created_by: Optional[str] = Field(None, description="Who created this checklist")
    last_updated: datetime = Field(default_factory=datetime.now, description="Last update timestamp")

# ============================================
# AGGREGATE MODELS
# ============================================

class ContractAnalysisReport(BaseModel):
    """Comprehensive analysis report for a contract"""
    contract_id: str = Field(..., description="ID of the contract")
    contract_name: str = Field(..., description="Name of the contract")
    report_timestamp: datetime = Field(default_factory=datetime.now)

    # Extraction results
    extracted_dates: Optional[ExtractedDates] = Field(None, description="Extracted dates if run")
    commercial_terms: Optional[CommercialTerms] = Field(None, description="Commercial terms if extracted")
    legal_terms: Optional[LegalTerms] = Field(None, description="Legal terms if extracted")

    # Analysis results
    risk_assessment: Optional[RiskAssessment] = Field(None, description="Risk analysis if run")

    # Drafting results
    drafted_amendment: Optional[DraftedAmendment] = Field(None, description="Amendment if drafted")

    # Comparison results
    comparison: Optional[DocumentComparison] = Field(None, description="Comparison if run")

    # Verification results
    deal_verification: Optional[DealVerificationReport] = Field(None, description="Verification if run")

    # Closing results
    closing_checklist: Optional[ClosingChecklist] = Field(None, description="Checklist if generated")

    # Summary
    executive_summary: str = Field(..., description="High-level summary of analysis")
    key_findings: List[str] = Field(default_factory=list, description="Key takeaways")
    recommended_actions: List[str] = Field(default_factory=list, description="Next steps")

    workflow_executed: str = Field(..., description="Which workflow was run")
    processing_time_seconds: float = Field(..., description="How long analysis took")
