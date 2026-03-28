"""
timeline/agent.py
~~~~~~~~~~~~~~~~~
Timeline Extractor — runs as a non-fatal sub-step of the Registrar stage.

Extracts a chronological list of dated events from both parties' Clerk outputs
and the undisputed background, producing a CaseTimeline.

Public API:
    run_timeline_extractor(model, case_title, petitioner_submission, respondent_submission, undisputed_background)
        -> CaseTimeline
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from .schema import CaseTimeline
from ..clerk.schema import StandardizedPartySubmission
from pageindex.shared.llm import (
    _chat,
    _agent_temperature,
    _resolve_model,
    load_file_prompt,
    load_skills_file,
)

log = logging.getLogger(__name__)
_DIR = Path(__file__).parent


def run_timeline_extractor(
    model: str,
    case_title: str,
    petitioner_submission: Optional[StandardizedPartySubmission],
    respondent_submission: Optional[StandardizedPartySubmission],
    undisputed_background: list[str],
) -> CaseTimeline:
    """
    Extract a chronological timeline of dated events from both submissions.

    Args:
        model:                   LiteLLM model string.
        case_title:              Human-readable case name.
        petitioner_submission:   Clerk output for the Petitioner (may be None).
        respondent_submission:   Clerk output for the Respondent (may be None).
        undisputed_background:   List of undisputed fact strings from the Registrar.

    Returns:
        CaseTimeline with events sorted chronologically.
    """
    _model = _resolve_model("fast", model)
    _temp  = _agent_temperature("timeline")

    log.info("Timeline Extractor | case=%s | model=%s", case_title, _model)

    def _facts_json(sub: Optional[StandardizedPartySubmission]) -> str:
        if not sub:
            return "[]"
        return json.dumps([
            {"statement": f.statement, "page": f.page_index}
            for f in sub.extracted_facts
        ], ensure_ascii=False, indent=2)

    undisputed_text = "\n".join(f"- {fact}" for fact in undisputed_background) or "(none)"

    prompt = load_file_prompt(
        _DIR / "task.md",
        case_title=case_title,
        undisputed_background=undisputed_text,
        petitioner_facts_json=_facts_json(petitioner_submission),
        respondent_facts_json=_facts_json(respondent_submission),
    )

    result: CaseTimeline = _chat(
        _model, prompt, CaseTimeline,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="timeline",
    )

    # Sort events by date_sort (nulls at end)
    result.events.sort(key=lambda e: (e.date_sort is None, e.date_sort or ""))

    log.info("Timeline Extractor done | events=%d", len(result.events))
    return result
