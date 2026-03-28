"""
registrar/agent.py
~~~~~~~~~~~~~~~~~~
Registrar Agent — Stage 2 of the 4-Agent Pipeline.

Reads both parties' AnalystOutputs and produces the AdversarialMatrix:
  - Neutral issue framing (formerly stage 3)
  - Per-issue procedural analysis (formerly stage 4)

If the human reviewer previously rejected a matrix, the rejection reason is
injected into this prompt so the agent can correct its approach.

Public API:
    run_registrar(model, petitioner_analyst, respondent_analyst, rejection_feedback=None)
        -> AdversarialMatrix
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Union

from .schema import AdversarialMatrix
from ..analyst.schema import AnalystOutput
# Legacy support: also accept old StandardizedPartySubmission if called from old code paths
# Clerk is still in the old agents location
from pageindex.domains.legal_adjudication.agents.clerk.schema import StandardizedPartySubmission
from pageindex.shared.llm import (
    _chat,
    _agent_temperature,
    _resolve_model,
    load_file_prompt,
    load_skills_file,
)

log = logging.getLogger(__name__)

_DIR = Path(__file__).parent   # pageindex/agents/registrar/

PartyOutput = Union[AnalystOutput, StandardizedPartySubmission]


def run_registrar(
    model: str,
    petitioner_analyst: PartyOutput,
    respondent_analyst: PartyOutput,
    rejection_feedback: str | None = None,
    # Legacy keyword args — ignored when AnalystOutput is provided
    petitioner_submission: PartyOutput | None = None,
    respondent_submission: PartyOutput | None = None,
    petitioner_audit=None,
    respondent_audit=None,
) -> AdversarialMatrix:
    """
    Frame all contested issues + perform per-issue procedural analysis.

    Args:
        model:               LiteLLM model string (fallback if config tier absent)
        petitioner_analyst:  AnalystOutput for the Petitioner (or legacy StandardizedPartySubmission)
        respondent_analyst:  AnalystOutput for the Respondent (or legacy StandardizedPartySubmission)
        rejection_feedback:  Reason a prior matrix was rejected. Injected into prompt.

    Returns:
        AdversarialMatrix with human_review_status = "pending" and per-issue procedural flags
    """
    # Handle legacy call signature (pipeline re-run with old clerk outputs)
    if petitioner_submission is not None and not isinstance(petitioner_analyst, (AnalystOutput, StandardizedPartySubmission)):
        petitioner_analyst = petitioner_submission
    if respondent_submission is not None and not isinstance(respondent_analyst, (AnalystOutput, StandardizedPartySubmission)):
        respondent_analyst = respondent_submission

    _model = _resolve_model("balanced", model)
    _temp  = _agent_temperature("registrar")

    log.info(
        "Registrar Agent | model=%s | rerun=%s",
        _model, bool(rejection_feedback),
    )

    _feedback = (
        f"IMPORTANT — a previous version of this matrix was rejected by the human reviewer "
        f"with the following feedback. Address these issues in your new matrix:\n\n{rejection_feedback}"
        if rejection_feedback
        else "No prior rejection — this is the first run of the Registrar Agent for this case."
    )

    prompt = load_file_prompt(
        _DIR / "task.md",
        petitioner_analyst_json=petitioner_analyst.model_dump_json(indent=2),
        respondent_analyst_json=respondent_analyst.model_dump_json(indent=2),
        rejection_feedback=_feedback,
    )

    result: AdversarialMatrix = _chat(
        _model, prompt, AdversarialMatrix,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="registrar",
    )

    log.info(
        "Registrar Agent done | undisputed_facts=%d | framed_issues=%d | "
        "issues_barred=%d | issues_to_proceed=%d",
        len(result.undisputed_background),
        len(result.framed_issues),
        sum(1 for i in result.framed_issues if not i.proceed),
        sum(1 for i in result.framed_issues if i.proceed),
    )
    result.human_review_status = "pending"   # always reset — human must approve
    return result
