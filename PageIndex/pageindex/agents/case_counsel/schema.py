"""case_counsel/schema.py"""
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field


class CounselSource(BaseModel):
    agent: Literal["clerk", "verifier", "registrar", "procedural", "devils_advocate", "judge", "drafter", "document"] = Field(
        description="Which pipeline agent or document this source comes from."
    )
    detail: str = Field(description="Specific reference within that agent's output (e.g. 'Issue 2', 'Petitioner fact 3', 'limitation bar finding').")


class CounselReply(BaseModel):
    """Output of the Case Counsel agent."""
    answer: str = Field(description="Answer to the user's question about the case, drawing on all available pipeline outputs. Use plain prose.")
    sources: list[CounselSource] = Field(default_factory=list, description="Pipeline output anchors cited in the answer.")
