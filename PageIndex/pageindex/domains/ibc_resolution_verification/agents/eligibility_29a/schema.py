"""
schema.py — Section 29A Eligibility Agent Response Models
==========================================================
"""

from pydantic import BaseModel, Field
from typing import Literal, Optional, List


class Section29ACheck(BaseModel):
    """Individual check for Section 29A disqualification."""
    criterion_code: str = Field(
        description="Section 29A subsection, e.g., '29A(a)', '29A(b)', '29A(e)'"
    )
    description: str = Field(
        description="Full text description of the disqualification criterion"
    )
    is_violated: bool = Field(
        description="True if applicant violates this criterion"
    )
    evidence: Optional[str] = Field(
        default=None,
        description="Evidence from documents (quotes, references, page numbers)"
    )
    confidence: Literal["high", "medium", "low"] = Field(
        default="medium",
        description="Confidence based on evidence quality"
    )
    reasoning: str = Field(
        description="Legal reasoning for the conclusion"
    )


class RelatedPartyInfo(BaseModel):
    """Information about related party relationships."""
    party_name: str
    relationship_type: str = Field(
        description="e.g., 'promoter', 'subsidiary', 'associate', 'relative'"
    )
    connection_to_cd: str = Field(
        description="How related to corporate debtor"
    )
    potential_29a_trigger: bool = False
    notes: Optional[str] = None


class DocumentDisclosureCheck(BaseModel):
    """Check for material disclosures in documents."""
    item: str = Field(description="What should have been disclosed")
    is_disclosed: bool
    document_reference: Optional[str] = None
    completeness: Literal["complete", "partial", "missing", "ambiguous"] = "missing"
    notes: Optional[str] = None


class ApplicantProfileExtracted(BaseModel):
    """Profile of resolution applicant extracted from documents."""
    applicant_name: str
    applicant_type: Literal["individual", "corporate", "llp", "partnership", "consortium", "foreign", "other"]

    # For corporate/LLP
    cin: Optional[str] = None
    pan: Optional[str] = None
    registration_number: Optional[str] = None
    date_of_incorporation: Optional[str] = None

    # For individuals
    din: Optional[str] = None  # Director Identification Number
    pan_individual: Optional[str] = None

    # Address
    registered_address: Optional[str] = None
    business_address: Optional[str] = None

    # Consortium members (if applicable)
    consortium_members: List[dict] = Field(default_factory=list)

    # Promoter/Director info
    promoters: List[str] = Field(default_factory=list)
    directors: List[str] = Field(default_factory=list)
    partners: List[str] = Field(default_factory=list)  # For LLPs/partnerships


class Section29AReport(BaseModel):
    """
    Complete Section 29A eligibility verification report.
    This is the main output of the eligibility agent.
    """

    # Matter identification
    corporate_debtor_name: str = Field(description="Name of the corporate debtor")
    applicant_name: str = Field(description="Name of the resolution applicant")
    insolvency_type: Literal["cirp", "pre_pack"] = Field(
        default="cirp",
        description="Type of insolvency proceeding"
    )

    # Overall eligibility
    is_eligible: bool = Field(
        description="True if NO disqualifications found (overall eligibility)"
    )

    # Detailed checks - one per Section 29A criterion
    individual_checks: List[Section29ACheck] = Field(
        default_factory=list,
        description="Each disqualification criterion check"
    )

    # Related party analysis
    related_parties: List[RelatedPartyInfo] = Field(
        default_factory=list,
        description="Identified related parties and their potential impact"
    )

    # Document disclosure analysis
    disclosure_checks: List[DocumentDisclosureCheck] = Field(
        default_factory=list,
        description="Material disclosure completeness checks"
    )

    # Summary of issues found
    summary_disqualifications: List[str] = Field(
        default_factory=list,
        description="List of violated criterion codes (e.g., '29A(a)', '29A(e)')"
    )

    # Red flags for manual review
    red_flags: List[str] = Field(
        default_factory=list,
        description="Concerns requiring deeper review by IP"
    )

    # Extracted applicant profile
    applicant_profile: Optional[ApplicantProfileExtracted] = None

    # Confidence and recommendation
    confidence_score: int = Field(
        ge=0,
        le=100,
        description="Overall confidence in eligibility assessment (0-100)"
    )

    recommendation: Literal[
        "eligible",
        "ineligible",
        "review_required",
        "insufficient_information"
    ] = Field(
        default="review_required",
        description="Final recommendation based on analysis"
    )

    recommendation_reasoning: str = Field(
        description="Detailed reasoning for the recommendation"
    )

    # Pre-pack specific (if applicable)
    pre_pack_specific_notes: Optional[str] = Field(
        default=None,
        description="Any pre-pack specific considerations"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "corporate_debtor_name": "ABC Manufacturing Pvt Ltd",
                "applicant_name": "XYZ Consortium",
                "insolvency_type": "cirp",
                "is_eligible": False,
                "individual_checks": [
                    {
                        "criterion_code": "29A(e)",
                        "description": "Promoter of corporate debtor with NPA account for 1+ years",
                        "is_violated": True,
                        "evidence": "Mr. Ramesh Kumar is listed as promoter of CD in IM (Page 12) and is director of applicant entity XYZ Holdings per Resolution Plan (Clause 3.2)",
                        "confidence": "high",
                        "reasoning": "Applicant consortium includes entity controlled by CD promoter. CD account was NPA since 2019 per IM (Page 45). This triggers 29A(e) disqualification."
                    },
                    {
                        "criterion_code": "29A(a)",
                        "description": "Undischarged insolvent",
                        "is_violated": False,
                        "evidence": "No mention of insolvency proceedings for any applicant entity or member",
                        "confidence": "medium",
                        "reasoning": "Searched all documents. No insolvency petitions, adjudication orders, or discharge certificates mentioned."
                    }
                ],
                "related_parties": [
                    {
                        "party_name": "XYZ Holdings Pvt Ltd",
                        "relationship_type": "promoter",
                        "connection_to_cd": "Mr. Ramesh Kumar is common promoter; director of XYZ Holdings was promoter of CD",
                        "potential_29a_trigger": True,
                        "notes": "Key disqualification trigger - promoter involvement"
                    }
                ],
                "summary_disqualifications": ["29A(e)"],
                "red_flags": [
                    "Complex ownership structure with offshore entities - requires UBO verification",
                    "Change in applicant structure 30 days before plan submission"
                ],
                "confidence_score": 85,
                "recommendation": "ineligible",
                "recommendation_reasoning": "Clear violation of Section 29A(e). Applicant consortium includes entity controlled by promoter of CD. The CD account has been NPA for more than 1 year. This is a mandatory disqualification with no waiver mechanism under current law."
            }
        }
