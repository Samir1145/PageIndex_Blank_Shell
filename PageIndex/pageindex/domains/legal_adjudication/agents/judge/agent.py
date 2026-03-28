"""
judge/agent.py
~~~~~~~~~~~~~~
Judge Agent — Stage 4 of the 4-Agent Pipeline.

Optimized to a single LLM call that handles all cleared issues + final order
in one pass, replacing the previous N+1 sequential calls.

Public API (new):
    run_judge(model, case_title, background_facts, issues,
              citation_audit_summary="") -> DraftCourtOrder

Legacy API (retained for backward compatibility):
    run_judge_on_issue(model, case_title, background_facts, issue) -> ReasonedDecision
    run_judge_final_order(model, case_title, background_facts, reasoned_decisions) -> str
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

from pydantic import BaseModel

from .schema import DraftCourtOrder, ReasonedDecision
from pageindex.domains.legal_adjudication.agents.registrar.schema import FramedIssue
from pageindex.shared.llm import (
    _chat,
    _agent_temperature,
    _resolve_model,
    load_file_prompt,
    load_skills_file,
)

log = logging.getLogger(__name__)

_DIR = Path(__file__).parent   # pageindex/agents/judge/


# ---------------------------------------------------------------------------
# New single-call API
# ---------------------------------------------------------------------------

def run_judge(
    model: str,
    case_title: str,
    background_facts: str,
    issues: list[FramedIssue],
    citation_audit_summary: str = "",
) -> DraftCourtOrder:
    """
    Adjudicate all cleared issues and produce a final order in a single LLM call.

    Args:
        model:                  LiteLLM model string (fallback if config tier absent)
        case_title:             Human-readable case name
        background_facts:       Narrative of undisputed facts (from AdversarialMatrix)
        issues:                 FramedIssues with proceed=True (cleared by Registrar)
        citation_audit_summary: Optional citation audit findings for weighting precedents

    Returns:
        DraftCourtOrder with all ReasonedDecisions + final_order
    """
    _model = _resolve_model("powerful", model)
    _temp  = _agent_temperature("judge")

    log.info("Judge Agent (single-call) | issues=%d | model=%s", len(issues), _model)

    citation_audit_section = ""
    if citation_audit_summary:
        citation_audit_section = (
            "## Citation Audit Findings\n\n"
            "The Citation Auditor independently verified case-law citations relied on by both parties.\n"
            "Use these findings to calibrate your reliance on cited precedents:\n\n"
            + citation_audit_summary
            + "\n\nWhen a citation is marked **not found** or **misrepresented**, discount it. "
            "When marked **unverified** (API unavailable), treat as unconfirmed."
        )

    prompt = load_file_prompt(
        _DIR / "task.md",
        case_title=case_title,
        background_facts=background_facts,
        issues_json=json.dumps([i.model_dump() for i in issues], indent=2),
        citation_audit_section=citation_audit_section,
    )

    result: DraftCourtOrder = _chat(
        _model, prompt, DraftCourtOrder,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="judge",
    )

    # Ensure case_title and background_facts are set (the model should set them but be safe)
    result.case_title = case_title
    if not result.background_facts:
        result.background_facts = background_facts

    log.info(
        "Judge Agent done | issues_decided=%d | final_order_length=%d chars",
        len(result.reasoned_decisions),
        len(result.final_order),
    )
    return result


# ---------------------------------------------------------------------------
# Legacy API — retained for backward compatibility
# ---------------------------------------------------------------------------

def run_judge_on_issue(
    model: str,
    case_title: str,
    background_facts: str,
    issue: FramedIssue,
    citation_audit_summary: str = "",
) -> ReasonedDecision:
    """
    LEGACY: Apply IRAC reasoning to a single framed issue.
    New code should use run_judge() for a single-pass multi-issue call.
    """
    _model = _resolve_model("powerful", model)
    _temp  = _agent_temperature("judge")

    log.info("Judge Agent (IRAC legacy) | issue_id=%s | model=%s", issue.issue_id, _model)

    citation_audit_section = ""
    if citation_audit_summary:
        citation_audit_section = (
            "## Citation Audit Findings\n\n"
            "The Citation Auditor independently verified case-law citations relied on by both parties.\n"
            "Use these findings to calibrate your reliance on cited precedents:\n\n"
            + citation_audit_summary
            + "\n\nWhen a citation is marked **not found** or **misrepresented**, discount it in your "
            "analysis. When marked **unverified** (API unavailable), treat as unconfirmed and note the limitation."
        )

    prompt = load_file_prompt(
        _DIR / "task_irac.md",
        case_title=case_title,
        background_facts=background_facts,
        issue_json=issue.model_dump_json(indent=2),
        citation_audit_section=citation_audit_section,
    )

    result: ReasonedDecision = _chat(
        _model, prompt, ReasonedDecision,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="judge",
    )

    log.info("Judge Agent done | issue_id=%s | conclusion=%s", result.issue_id, result.conclusion[:80])
    return result


def run_judge_final_order(
    model: str,
    case_title: str,
    background_facts: str,
    reasoned_decisions: list[ReasonedDecision],
) -> str:
    """
    LEGACY: Synthesise all per-issue ReasonedDecisions into a final order paragraph.
    New code should use run_judge() which produces the final_order in the same call.
    """
    _model = _resolve_model("powerful", model)
    _temp  = _agent_temperature("judge")

    log.info("Judge Agent (final order legacy) | issues=%d | model=%s", len(reasoned_decisions), _model)

    prompt = load_file_prompt(
        _DIR / "task_final_order.md",
        case_title=case_title,
        background_facts=background_facts,
        reasoned_decisions_json=json.dumps([rd.model_dump() for rd in reasoned_decisions], indent=2),
    )

    class _FinalOrder(BaseModel):
        final_order: str

    result: _FinalOrder = _chat(
        _model, prompt, _FinalOrder,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="judge_final",
    )

    log.info("Judge Agent final order done | length=%d chars", len(result.final_order))
    return result.final_order
