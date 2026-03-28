"""
analyst/agent.py
~~~~~~~~~~~~~~~~
Analyst Agent — Stage 1 of the 4-Agent Pipeline.

Merges Clerk (extraction) + Verifier (audit) into a single LLM pass,
cutting two sequential calls per party down to one.

Two operating modes:

  Mode A (framing)  — preferred, uses pre-extracted document analysis
    When facts_json, citations_json, issues_json, prayers_json are available
    from the document-level analysis pipeline, the Analyst frames them into
    the strongest party submission and self-audits in the same call.
    No raw document text is injected.

  Mode B (extraction)  — fallback
    When no pre-extracted data is available, the Analyst reads the raw
    document text, extracts from scratch, and self-audits in one pass.

Public API:
    run_analyst(model, party_role, document_type,
                document_text="",
                plaint_data=None,
                pre_extracted_data=None)
        -> AnalystOutput
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Optional

from .schema import AnalystOutput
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


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _build_plaint_context(plaint_data: dict) -> str:
    """Render plaint data as a brief context block for the prompt."""
    try:
        meta       = plaint_data.get("plaint_metadata", {})
        body       = plaint_data.get("case_body", {})
        relief     = plaint_data.get("relief_and_verification", {})
        court      = meta.get("court", {})
        plaintiffs = meta.get("plaintiffs", [])
        defendants = meta.get("defendants", [])
        coa        = body.get("cause_of_action", {})
        juris      = body.get("jurisdiction_and_valuation", {})
        limitation = body.get("limitation", {})
        prayers    = relief.get("prayers", [])

        lines = ["## Pre-Extracted Plaint Structure (use to guide and confirm your output)\n"]
        if court.get("name"):
            lines.append(
                f"**Court:** {court['name']}"
                + (f", {court['location']}" if court.get("location") else "")
                + (f" ({court['jurisdiction_tier']})" if court.get("jurisdiction_tier") else "")
            )
        if plaintiffs:
            lines.append("**Plaintiffs/Petitioners:** " + "; ".join(p.get("name") or "Unknown" for p in plaintiffs))
        if defendants:
            lines.append("**Defendants/Respondents:** " + "; ".join(p.get("name") or "Unknown" for p in defendants))
        if coa.get("description"):
            lines.append(
                f"**Cause of Action:** {coa['description']}"
                + (f" (arose: {coa['date_arose']})" if coa.get("date_arose") else "")
            )
        if juris.get("pecuniary_valuation_inr"):
            lines.append(f"**Pecuniary Valuation:** ₹{juris['pecuniary_valuation_inr']:,.0f}")
        if limitation:
            lines.append(
                f"**Within Limitation:** {'Yes' if limitation.get('is_within_limitation') else 'No'}"
                + (f" — {limitation['exemption_claimed_grounds']}" if limitation.get("exemption_claimed_grounds") else "")
            )
        if prayers:
            lines.append(f"**Prayers ({len(prayers)}):** " + "; ".join(
                p.get("description") or p.get("prayer_type", "") for p in prayers
            ))
        return "\n" + "\n".join(lines) + "\n"
    except Exception:
        return ""


def _has_analysis(pre_extracted_data: Optional[dict]) -> bool:
    """Return True if pre-extracted data has enough content to use Mode A."""
    if not pre_extracted_data:
        return False
    return bool(
        pre_extracted_data.get("facts_json")
        or pre_extracted_data.get("citations_json")
        or pre_extracted_data.get("issues_json")
        or pre_extracted_data.get("prayers_json")
    )


def _safe_json(raw: Optional[str], fallback: str = "[]") -> str:
    """Return raw JSON string if valid, else fallback."""
    if not raw:
        return fallback
    try:
        json.loads(raw)
        return raw
    except Exception:
        return fallback


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_analyst(
    model: str,
    party_role: str,
    document_type: str,
    document_text: str = "",
    plaint_data: Optional[dict] = None,
    pre_extracted_data: Optional[dict] = None,
) -> AnalystOutput:
    """
    Extract a party submission and self-audit it in a single LLM pass.

    Args:
        model:               LiteLLM model string (fallback if config tier absent).
        party_role:          "Petitioner" or "Respondent".
        document_type:       e.g. "Petition", "Reply", "Affidavit".
        document_text:       Raw document text — used only in Mode B (fallback).
        plaint_data:         Optional pre-extracted plaint structure (context only).
        pre_extracted_data:  Dict from db.get_document_analysis() containing
                             facts_json, citations_json, issues_json, prayers_json.
                             When present, Mode A (frame + audit) is used.

    Returns:
        AnalystOutput  (submission + self-audit combined)
    """
    _model = _resolve_model("fast", model)
    _temp  = _agent_temperature("analyst")
    use_framing = _has_analysis(pre_extracted_data)
    mode = "A (framing)" if use_framing else "B (extraction)"

    log.info(
        "Analyst Agent | party_role=%s | document_type=%s | model=%s | mode=%s",
        party_role, document_type, _model, mode,
    )

    plaint_context = _build_plaint_context(plaint_data) if plaint_data else ""

    if use_framing:
        # ── Mode A: frame pre-extracted data + self-audit ──────────────────
        prompt = load_file_prompt(
            _DIR / "task_frame.md",
            party_role=party_role,
            document_type=document_type,
            facts_json=_safe_json(pre_extracted_data.get("facts_json")),
            citations_json=_safe_json(pre_extracted_data.get("citations_json")),
            issues_json=_safe_json(pre_extracted_data.get("issues_json")),
            prayers_json=_safe_json(pre_extracted_data.get("prayers_json")),
            plaint_context=plaint_context,
        )
    else:
        # ── Mode B: extract from raw text + self-audit (fallback) ──────────
        if not document_text:
            log.warning(
                "Analyst Agent | Mode B fallback but document_text is empty | party_role=%s",
                party_role,
            )
        prompt = load_file_prompt(
            _DIR / "task.md",
            party_role=party_role,
            document_type=document_type,
            document_text=_truncate_doc(document_text, _model),
            plaint_context=plaint_context,
        )

    result: AnalystOutput = _chat(
        _model, prompt, AnalystOutput,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="analyst",
    )

    log.info(
        "Analyst Agent done | party_role=%s | mode=%s | facts=%d | issues=%d | "
        "citations=%d | prayers=%d | confidence=%.2f | flags=%d",
        party_role, mode,
        len(result.extracted_facts),
        len(result.issues_raised),
        len(result.cited_laws_and_cases),
        len(result.prayers),
        result.overall_confidence,
        len(result.flags),
    )
    return result
