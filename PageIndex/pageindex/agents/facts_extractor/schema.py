"""facts_extractor/schema.py — Output schema for the Facts Extractor Agent."""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field


class DocumentFact(BaseModel):
    statement: str = Field(description="The factual claim as a clear, standalone sentence.")
    page_index: int = Field(description="1-based page number where this fact appears.")
    node_id: Optional[str] = Field(default=None, description="PageIndex node_id from [§ node_id] marker, if present.")
    party: Literal['Petitioner', 'Respondent', 'Court', 'General'] = Field(
        default='General',
        description="Which party asserts this fact, or 'Court' for judicial findings, 'General' for undisputed background."
    )


class ExtractedFacts(BaseModel):
    """Output of the Facts Extractor Agent."""
    facts: list[DocumentFact] = Field(description="All discrete factual claims, ordered by page_index.")
