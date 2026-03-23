"""prayers_extractor/schema.py — Output schema for the Prayers Extractor Agent."""
from __future__ import annotations
from typing import Optional
from pydantic import BaseModel, Field


class DocumentPrayer(BaseModel):
    relief_sought: str = Field(description="The specific relief requested, as stated in the document.")
    party: str = Field(default='Petitioner', description="Which party seeks this relief.")
    legal_basis: Optional[str] = Field(default=None, description="The legal issue or provision this prayer is based on.")
    interim: bool = Field(default=False, description="True if this is an urgent/interim prayer (stay, injunction, etc.).")
    page_index: Optional[int] = Field(default=None, description="Page where this prayer appears.")


class ExtractedPrayers(BaseModel):
    """Output of the Prayers Extractor Agent."""
    prayers: list[DocumentPrayer] = Field(description="All prayers for relief, in order of appearance.")
