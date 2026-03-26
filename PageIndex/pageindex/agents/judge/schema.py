"""
judge/schema.py
~~~~~~~~~~~~~~~
Output schemas for the Judge Agent.

The optimized Judge runs in a single call:
  run_judge() — IRAC on all issues + final order in one pass → DraftCourtOrder

Legacy two-phase API is retained for backward compatibility:
  run_judge_on_issue() — one IRAC call per issue → ReasonedDecision
  run_judge_final_order() — synthesises all decisions → DraftCourtOrder

DraftCourtOrder is the Judge's final product. It flows into the Drafter Agent.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ReasonedDecision(BaseModel):
    """
    IRAC analysis for a single framed issue.

    Produced by: Judge Agent per-issue call
    Aggregated into: DraftCourtOrder
    """
    issue_id:        str = Field(description="Must match an issue_id from the AdversarialMatrix.")
    issue_statement: str
    rule: str = Field(
        description="IRAC — Rule: the applicable law, statute, or binding precedent.",
    )
    analysis: str = Field(
        description="IRAC — Application: reasoning weighing both parties' arguments and citations.",
    )
    conclusion: str = Field(
        description="IRAC — Conclusion: specific ruling, e.g. 'Issue I-1 decided in favour of the Petitioner.'",
    )


class DraftCourtOrder(BaseModel):
    """
    Final output of the Judge Agent — all IRAC decisions + final order in one pass.

    Produced by:  Judge Agent  (stage 4 in 4-agent pipeline)
    Consumed by:  Drafter Agent (template formatting — no LLM call)
    """
    case_title:        str                   = Field(description="The human-readable case name.")
    background_facts:  str                   = Field(description="Cohesive narrative of undisputed facts.")
    reasoned_decisions: list[ReasonedDecision] = Field(description="One entry per adjudicated issue.")
    final_order:       str                   = Field(
        description="Ultimate disposition: 'The petition is allowed/dismissed...' with key directions.",
    )
