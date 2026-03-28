"""plaint_extractor/schema.py — Output schema for the Plaint Extractor Agent."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field


class Court(BaseModel):
    name: Optional[str] = Field(default=None, description="Full name of the court (e.g. 'High Court of Delhi').")
    location: Optional[str] = Field(default=None, description="City/district where the court is located.")
    jurisdiction_tier: Optional[Literal["Supreme Court", "High Court", "District Court", "Tribunal", "Other"]] = Field(
        default=None, description="Tier of the court in the judicial hierarchy."
    )


class Party(BaseModel):
    name: Optional[str] = Field(default=None, description="Full name of the party.")
    relative_name: Optional[str] = Field(default=None, description="Name of father/husband/guardian as written (e.g. 'S/o Ram Kumar').")
    age: Optional[int] = Field(default=None, description="Age of the party in years, if stated.")
    address: Optional[str] = Field(default=None, description="Residential/registered address as stated in the plaint.")
    special_status: Optional[str] = Field(default=None, description="Any special legal status (e.g. 'Minor', 'Karta of HUF', 'Deceased through LRs').")


class BackgroundFact(BaseModel):
    paragraph_number: Optional[int] = Field(default=None, description="Paragraph number in the plaint where this fact appears.")
    summary: Optional[str] = Field(default=None, description="One-sentence summary of the factual claim in this paragraph.")


class CauseOfAction(BaseModel):
    description: Optional[str] = Field(default=None, description="Brief description of what the cause of action is.")
    date_arose: Optional[str] = Field(default=None, description="Date on which the cause of action arose (ISO format if determinable).")
    is_continuing_breach: bool = Field(default=False, description="True if the plaint claims a continuing cause of action.")


class JurisdictionAndValuation(BaseModel):
    territorial_grounds: Optional[str] = Field(default=None, description="Stated basis for territorial jurisdiction (e.g. 'defendant resides within jurisdiction').")
    pecuniary_valuation_inr: Optional[float] = Field(default=None, description="Pecuniary valuation of the suit in INR.")
    court_fee_paid_inr: Optional[float] = Field(default=None, description="Court fee paid in INR.")


class Limitation(BaseModel):
    is_within_limitation: bool = Field(default=True, description="True if the plaint asserts the suit is within limitation.")
    exemption_claimed_grounds: Optional[str] = Field(default=None, description="Grounds claimed under Section 5 Limitation Act or similar, if any.")


class Prayer(BaseModel):
    prayer_type: Literal["recovery", "injunction", "declaration", "specific_performance", "other"] = Field(
        description="Category of relief sought."
    )
    description: Optional[str] = Field(default=None, description="What the party is asking for.")
    monetary_value_inr: Optional[float] = Field(default=None, description="Monetary amount sought in INR, if applicable.")


class RelinquishedClaims(BaseModel):
    has_relinquished: bool = Field(default=False, description="True if the plaintiff has relinquished any part of the claim for court fee purposes.")
    relinquished_amount_inr: Optional[float] = Field(default=None, description="Amount relinquished in INR.")
    reason: Optional[str] = Field(default=None, description="Reason given for relinquishment.")


class Verification(BaseModel):
    verified_by: Optional[str] = Field(default=None, description="Name of the person who verified the plaint.")
    place_of_verification: Optional[str] = Field(default=None, description="Place where verification was signed.")
    date_of_verification: Optional[str] = Field(default=None, description="Date of verification (ISO format if determinable).")
    paragraphs_true_to_knowledge: list[int] = Field(default_factory=list, description="Paragraph numbers stated as true to the verifier's knowledge.")
    paragraphs_true_to_belief: list[int] = Field(default_factory=list, description="Paragraph numbers stated as true to the verifier's belief.")


class PlaintMetadata(BaseModel):
    court: Court = Field(default_factory=Court)
    plaintiffs: list[Party] = Field(default_factory=list, description="All plaintiffs/petitioners named in the plaint.")
    defendants: list[Party] = Field(default_factory=list, description="All defendants/respondents named in the plaint.")


class CaseBody(BaseModel):
    background_facts: list[BackgroundFact] = Field(default_factory=list, description="Paragraph-by-paragraph factual background.")
    cause_of_action: CauseOfAction = Field(default_factory=CauseOfAction)
    jurisdiction_and_valuation: JurisdictionAndValuation = Field(default_factory=JurisdictionAndValuation)
    limitation: Limitation = Field(default_factory=Limitation)


class ReliefAndVerification(BaseModel):
    prayers: list[Prayer] = Field(default_factory=list, description="All specific reliefs sought.")
    relinquished_claims: RelinquishedClaims = Field(default_factory=RelinquishedClaims)
    verification: Verification = Field(default_factory=Verification)


class ExtractedPlaint(BaseModel):
    """Structured extraction of a court plaint / petition."""
    plaint_metadata: PlaintMetadata = Field(default_factory=PlaintMetadata)
    case_body: CaseBody = Field(default_factory=CaseBody)
    relief_and_verification: ReliefAndVerification = Field(default_factory=ReliefAndVerification)
