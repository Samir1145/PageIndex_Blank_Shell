"""
registrar/schema.py
~~~~~~~~~~~~~~~~~~~
Output schema for the Registrar Agent.

The Registrar produces an AdversarialMatrix — a neutral, side-by-side map
of every contested legal issue with both parties' positions documented.

FramedIssue is defined here because it is the Registrar's core output unit.
It flows through every downstream agent (Procedural, Devil's Advocate, Judge).

This object flows into:
  - Procedural Agent    (to check for procedural bars per issue)
  - Devil's Advocate    (to stress-test each cleared issue)
  - Judge Agent         (to adjudicate each cleared issue)
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field


class PartyStance(BaseModel):
    """One party's position on a single framed issue."""
    arguments:           list[str] = Field(description="Arguments made by this party on this issue.")
    supporting_citations: list[str] = Field(description="Citations invoked in support of these arguments.")


class FramedIssue(BaseModel):
    """
    A single contested legal issue, framed neutrally by the Registrar.

    The issue_id (e.g. I-1, I-2) is the provenance anchor that threads
    through Devil's Advocate and Judge.

    Procedural analysis is embedded here (formerly a separate Procedural Agent):
    - procedural_bar: the type of bar found, or "none"
    - procedural_severity: fatal | curable | advisory | null if no bar
    - proceed: False means the Judge skips this issue
    """
    issue_id:               str         = Field(description="Unique identifier, e.g. I-1, I-2, I-3.")
    neutral_issue_statement: str        = Field(description="The legal question stated without favouring either party.")
    petitioner_stance:       PartyStance
    respondent_stance:       PartyStance
    confidence: float = Field(
        default=0.5,
        description=(
            "0.0–1.0 score for how clearly and strongly this issue is contested. "
            "0.8–1.0 = both parties have strong, specific evidence; "
            "0.5–0.8 = contested but one side is thin; "
            "<0.5 = speculative or weakly evidenced."
        ),
    )
    confidence_rationale: Optional[str] = Field(
        default=None,
        description="One sentence explaining the confidence score.",
    )
    # ── Procedural analysis (absorbed from former Procedural Agent) ──────────
    procedural_bar: Literal[
        "none", "limitation", "jurisdiction", "standing", "res_judicata"
    ] = Field(
        default="none",
        description=(
            "Procedural bar on this specific issue, if any. "
            "'none' = procedurally clean and ready for adjudication."
        ),
    )
    procedural_severity: Optional[Literal["fatal", "curable", "advisory"]] = Field(
        default=None,
        description=(
            "Severity of the procedural bar. "
            "fatal = cannot be cured; curable = can be addressed; advisory = note only. "
            "Null when procedural_bar is 'none'."
        ),
    )
    procedural_note: Optional[str] = Field(
        default=None,
        description="One sentence explaining the procedural finding, citing the relevant law or principle.",
    )
    proceed: bool = Field(
        default=True,
        description=(
            "True = issue is procedurally clean and goes to the Judge. "
            "False = issue has a fatal or curable procedural bar and is flagged for review."
        ),
    )


class AdversarialMatrix(BaseModel):
    """
    Output of the Registrar Agent (stage 2 of the 4-agent pipeline).

    The Registrar now combines issue framing (formerly stage 3) with procedural
    analysis (formerly stage 4) in a single pass. Each FramedIssue carries its
    own procedural_bar, procedural_severity, and proceed flag.

    Produced by:  Registrar Agent  (stage 2)
    Consumed by:  Devil's Advocate (stage 3), Judge (stage 4)

    human_review_status is always set to 'pending' by the Registrar.
    A human must change it to 'approved' before the Judge Agent runs.
    """
    undisputed_background: list[str]      = Field(description="Facts agreed upon or not contested by either party.")
    framed_issues:         list[FramedIssue] = Field(description="All contested issues framed neutrally with both stances.")
    human_review_status:   Literal["pending", "approved", "rejected"] = Field(
        default="pending",
        description="Gate field. Judge will not run unless this is 'approved'.",
    )
