"""
verifier/agent.py
~~~~~~~~~~~~~~~~~
Verifier Agent — Stage 2 of the Adversarial Pipeline.

Two operating modes matching the Clerk Agent:

  Mode A (analysis audit) — preferred, ~10× faster
    When pre-extracted document analysis is available, cross-checks the Clerk's
    framed submission against the pre-extracted facts and citations as ground truth.
    No raw document text is injected.

  Mode B (text audit) — fallback
    When no pre-extracted data is available, audits the Clerk output against
    the original raw document text. Legacy path retained for compatibility.

Runs in the same thread as the Clerk — immediately after run_clerk() completes.

Public API:
    run_verifier(model, party_role, document_type, submission,
                 document_text="",          # Mode B fallback
                 pre_extracted_data=None)   # Mode A: dict from get_document_analysis()
        -> VerifiedPartySubmission
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from .schema import VerifiedPartySubmission
from ..clerk.schema import StandardizedPartySubmission
from pageindex.shared.llm import (
    _chat,
    _agent_temperature,
    _resolve_model,
    _truncate_doc,
    load_file_prompt,
    load_skills_file,
)

log = logging.getLogger(__name__)
_DIR = Path(__file__).parent


def _safe_json(raw: Optional[str], fallback: str = "[]") -> str:
    import json
    if not raw:
        return fallback
    try:
        json.loads(raw)
        return raw
    except Exception:
        return fallback


def run_verifier(
    model: str,
    party_role: str,
    document_type: str,
    submission: StandardizedPartySubmission,
    document_text: str = "",
    pre_extracted_data: Optional[dict] = None,
) -> VerifiedPartySubmission:
    """
    Audit a StandardizedPartySubmission.

    Args:
        model:               LiteLLM model string.
        party_role:          "Petitioner" or "Respondent".
        document_type:       e.g. "Petition", "Reply".
        submission:          Clerk Agent output to audit.
        document_text:       Raw document text — used only in Mode B fallback.
        pre_extracted_data:  Dict from db.get_document_analysis() with
                             facts_json, citations_json. When present, Mode A is used.

    Returns:
        VerifiedPartySubmission
    """
    _model = _resolve_model("fast", model)
    _temp  = _agent_temperature("verifier")

    has_analysis = bool(
        pre_extracted_data
        and (pre_extracted_data.get("facts_json") or pre_extracted_data.get("citations_json"))
    )
    mode = "A (analysis audit)" if has_analysis else "B (text audit)"

    log.info(
        "Verifier Agent | party_role=%s | document_type=%s | model=%s | mode=%s",
        party_role, document_type, _model, mode,
    )

    if has_analysis:
        # ── Mode A: audit against pre-extracted data ───────────────────────
        prompt = load_file_prompt(
            _DIR / "task_analysis.md",
            party_role=party_role,
            document_type=document_type,
            submission_json=submission.model_dump_json(indent=2),
            facts_json=_safe_json(pre_extracted_data.get("facts_json")),
            citations_json=_safe_json(pre_extracted_data.get("citations_json")),
        )
    else:
        # ── Mode B: audit against raw document text (legacy) ──────────────
        if not document_text:
            log.warning("Verifier Mode B but document_text is empty | party_role=%s", party_role)
        prompt = load_file_prompt(
            _DIR / "task.md",
            party_role=party_role,
            document_type=document_type,
            submission_json=submission.model_dump_json(indent=2),
            document_text=_truncate_doc(document_text, _model),
        )

    result: VerifiedPartySubmission = _chat(
        _model, prompt, VerifiedPartySubmission,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="verifier",
    )

    log.info(
        "Verifier Agent done | party_role=%s | mode=%s | confidence=%.2f | flags=%d | contradictions=%d",
        party_role, mode,
        result.overall_confidence,
        len(result.flags),
        len(result.internal_contradictions),
    )
    return result
