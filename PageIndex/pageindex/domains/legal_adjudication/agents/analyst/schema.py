"""
analyst/schema.py
~~~~~~~~~~~~~~~~~
Output schema for the Analyst Agent.

The Analyst combines Clerk (extraction) + Verifier (audit) into a single pass.
One AnalystOutput is produced per party document.

This object flows into:
  - Registrar Agent (replaces both StandardizedPartySubmission + VerifiedPartySubmission)
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Submission fields  (formerly Clerk)
# ---------------------------------------------------------------------------

class ExtractedFact(BaseModel):
    """A single factual claim made by the party, anchored to a page and section."""
    statement:  str           = Field(description="The factual claim as a clear, standalone sentence.")
    page_index: int           = Field(description="1-based page number where this fact appears.")
    node_id:    Optional[str] = Field(
        default=None,
        description=(
            "PageIndex node_id of the section (e.g. '0003'). "
            "Populate from the [§ node_id | ...] marker. Null if no markers present."
        ),
    )
    verified: bool = Field(
        default=False,
        description="True only if this statement appears verbatim or near-verbatim in the source.",
    )


class CitedLaw(BaseModel):
    """A statute, rule, or case citation referenced by the party."""
    citation:   str           = Field(description="Citation exactly as written in the document.")
    page_index: Optional[int] = Field(default=None, description="Page where this citation appears.")
    verified:   bool          = Field(
        default=False,
        description="True if this citation string was found in the source document text.",
    )


# ---------------------------------------------------------------------------
# Audit fields  (formerly Verifier)
# ---------------------------------------------------------------------------

class CitationAuditEntry(BaseModel):
    """Audit result for one citation."""
    citation:            str           = Field(description="The citation string being audited.")
    found_in_page_text:  bool          = Field(description="True if this citation was located in the document.")
    exact_quote:         Optional[str] = Field(default=None, description="Verbatim passage found, if any.")


class AnalystFlag(BaseModel):
    """A specific problem found during self-audit."""
    flag_type: Literal[
        "unsupported_fact",
        "internal_contradiction",
        "citation_not_found",
        "prayer_without_basis",
        "overstated_claim",
    ] = Field(description="Category of the issue found.")
    severity:       Literal["error", "warning"] = Field(
        description="error = likely false or fabricated; warning = needs human attention.",
    )
    affected_field: str = Field(description="Which field triggered this flag, e.g. 'extracted_facts[2]'.")
    description:    str = Field(description="Clear explanation of what is wrong.")


# ---------------------------------------------------------------------------
# Combined output
# ---------------------------------------------------------------------------

class AnalystOutput(BaseModel):
    """
    Output of the Analyst Agent — one instance per party document.

    Combines extraction (formerly Clerk) + self-audit (formerly Verifier)
    into a single structured object produced in one LLM pass.

    Produced by:  Analyst Agent  (stage 1)
    Consumed by:  Registrar Agent (stage 2)
    """
    # --- Submission ---
    party_role:    Literal["Petitioner", "Respondent"] = Field(
        description="Which party filed this document.",
    )
    document_type: Literal["Petition", "Reply", "Rejoinder", "Affidavit", "Exhibit", "Other"] = Field(
        default="Petition",
        description="Type of legal document.",
    )
    extracted_facts:      list[ExtractedFact] = Field(description="Key factual claims, each anchored to a page.")
    issues_raised:        list[str]           = Field(description="Legal issues explicitly raised by this party.")
    cited_laws_and_cases: list[CitedLaw]      = Field(description="All statutes, rules, and case citations referenced.")
    prayers:              list[str]           = Field(description="Specific reliefs sought by this party.")

    # --- Self-audit ---
    overall_confidence:      float                  = Field(
        description="0.0–1.0: how well the extracted submission is corroborated by the source. Typically 0.6–0.95.",
    )
    flags:                   list[AnalystFlag]       = Field(default_factory=list, description="Issues found. Empty = clean.")
    citation_audit:          list[CitationAuditEntry] = Field(default_factory=list, description="One entry per citation.")
    internal_contradictions: list[str]               = Field(
        default_factory=list,
        description="Cases where the party's own submission contradicts itself.",
    )
