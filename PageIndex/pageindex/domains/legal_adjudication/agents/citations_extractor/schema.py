"""citations_extractor/schema.py — Output schema for the Citations Extractor Agent."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field


class DocumentCitation(BaseModel):
    citation: str = Field(description="The citation exactly as written in the document.")
    type: Literal['case', 'statute', 'rule', 'other'] = Field(
        description="'case' for judgments, 'statute' for Acts/Sections, 'rule' for procedural rules, 'other' otherwise."
    )
    page_index: Optional[int] = Field(default=None, description="Page where this citation appears.")
    node_id: Optional[str] = Field(default=None, description="PageIndex node_id from [§ node_id] marker, if present.")
    context: str = Field(default='', description="One sentence on how this citation is used in the argument.")
    verbatim_found: bool = Field(default=True, description="True if this citation string appears verbatim in the text.")


class ExtractedCitations(BaseModel):
    """Output of the Citations Extractor Agent."""
    citations: list[DocumentCitation] = Field(description="All citations, ordered by page_index.")
