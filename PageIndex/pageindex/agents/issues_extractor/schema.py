"""issues_extractor/schema.py — Output schema for the Issues Extractor Agent."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field


class DocumentIssue(BaseModel):
    issue_statement: str = Field(description="Neutral framing of the legal issue as a question (e.g. 'Whether X...').")
    issue_type: Literal['jurisdictional', 'substantive', 'procedural', 'limitation', 'other'] = Field(
        description="Nature of the issue."
    )
    party_raising: Literal['Petitioner', 'Respondent', 'Court', 'Both'] = Field(
        default='Both',
        description="Which party raises this issue, or 'Court' if framed by the court, 'Both' if contested."
    )
    petitioner_position: Optional[str] = Field(default=None, description="One sentence summary of Petitioner's position on this issue.")
    respondent_position: Optional[str] = Field(default=None, description="One sentence summary of Respondent's position on this issue.")
    supporting_citations: list[str] = Field(default_factory=list, description="Key citations relevant to this issue.")


class ExtractedIssues(BaseModel):
    """Output of the Issues Extractor Agent."""
    issues: list[DocumentIssue] = Field(description="All legal issues framed neutrally.")
