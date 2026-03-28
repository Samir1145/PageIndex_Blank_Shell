"""
note_builder/agent.py
~~~~~~~~~~~~~~~~~~~~~
Note Builder Agent — document-level AI note generation.

Two modes:
  - Analysis mode (preferred): pass analysis_data dict (facts, citations, issues from
    DocExtractorOutput + IssuesExtractor). Eliminates the large document text injection.
    Uses fast model tier.
  - Legacy mode: pass document_text (full page text). Uses fast model tier.

Public API:
    run_note_builder(model, document_text="", analysis_data=None) -> GeneratedNotes
"""

from __future__ import annotations

import logging
from pathlib import Path

from .schema import GeneratedNotes
from pageindex.shared.llm import (
    _chat,
    _agent_temperature,
    _resolve_model,
    _truncate_doc,
    load_skills_file,
)

log = logging.getLogger(__name__)

_DIR = Path(__file__).parent


def run_note_builder(
    model: str,
    document_text: str = "",
    analysis_data: dict | None = None,
) -> GeneratedNotes:
    """
    Generate structured notes from a document.

    Args:
        model:          LiteLLM model string (fast tier always used)
        document_text:  Full plain-text content (used only when analysis_data is absent)
        analysis_data:  Dict with keys 'facts', 'citations', 'issues', 'prayers', 'plaint'
                        (from db.get_document_analysis parsed JSON blobs). When provided,
                        no raw document text is injected — much cheaper.

    Returns:
        GeneratedNotes
    """
    _model = _resolve_model("fast", model)   # fast for both modes (was balanced before)
    _temp  = _agent_temperature("note_builder")
    analysis_mode = bool(analysis_data)

    log.info(
        "Note Builder Agent | model=%s | mode=%s | text_len=%d",
        _model, "analysis" if analysis_mode else "legacy", len(document_text)
    )

    if analysis_mode:
        # ── Analysis mode: build prompt from structured JSON ──────────────────
        ad = analysis_data
        context_parts: list[str] = []

        # Parties + CoA from plaint
        plaint = ad.get('plaint') or {}
        pm = plaint.get('plaint_metadata', {})
        cb = plaint.get('case_body', {})
        plaintiffs = [p.get('name', '') for p in pm.get('plaintiffs', []) if p.get('name')]
        defendants = [d.get('name', '') for d in pm.get('defendants', []) if d.get('name')]
        if plaintiffs or defendants:
            context_parts.append(
                "## Parties\n"
                + (f"Petitioner(s): {', '.join(plaintiffs)}\n" if plaintiffs else "")
                + (f"Respondent(s): {', '.join(defendants)}\n" if defendants else "")
            )
        coa = cb.get('cause_of_action', {})
        if coa.get('description'):
            context_parts.append(f"## Cause of Action\n{coa['description']}")

        # Issues
        issues = ad.get('issues') or []
        if issues:
            issue_lines = "\n".join(
                f"  [{i.get('issue_type','other')}] {i.get('issue_statement','')}"
                for i in issues[:20]
            )
            context_parts.append(f"## Legal Issues in Dispute\n{issue_lines}")

        # Facts
        facts = ad.get('facts') or []
        if facts:
            fact_lines = "\n".join(
                f"  [{f.get('party','General')}] p.{f.get('page_index','?')}: {f.get('statement','')}"
                for f in facts[:80]
            )
            context_parts.append(f"## Extracted Facts\n{fact_lines}")

        # Citations
        citations = ad.get('citations') or []
        if citations:
            cit_lines = "\n".join(
                f"  [{c.get('type','other')}] {c.get('citation','')}"
                + (f" — {c.get('context','')}" if c.get('context') else "")
                for c in citations[:40]
            )
            context_parts.append(f"## Legal Citations\n{cit_lines}")

        # Prayers
        prayers = ad.get('prayers') or []
        if prayers:
            prayer_lines = "\n".join(
                f"  [{p.get('party','Petitioner')}] {p.get('relief_sought','')}"
                + (" [INTERIM]" if p.get('interim') else "")
                for p in prayers
            )
            context_parts.append(f"## Prayers for Relief\n{prayer_lines}")

        context_block = "\n\n".join(context_parts)

        prompt = (
            "You are a senior legal clerk generating structured notes from a court document's pre-extracted data.\n\n"
            "For each item of significance, generate a note with the appropriate type:\n"
            "  'summary'   — concise summary of a fact/issue's legal significance\n"
            "  'flag'      — legally significant admission, contradiction, risk, or procedural issue\n"
            "  'quote'     — key phrase worth preserving exactly\n"
            "  'cross_ref' — observation referencing how one fact/issue connects to another\n\n"
            "For 'flag' notes, set severity: high / medium / low.\n"
            "Use page_index from facts/citations where available. "
            "Set anchor_title to the most relevant issue or fact heading.\n"
            "Do not produce notes for boilerplate.\n\n"
            f"{context_block}"
        )
    else:
        # ── Legacy mode: full document text ───────────────────────────────────
        prompt = (
            "Read the court document below and generate structured notes for use during adjudication.\n\n"
            "The document text includes:\n"
            "- `[PAGE N]` markers for page boundaries (use for page_index)\n"
            "- `[§ node_id | Section Title]` markers (use node_id and anchor_title)\n\n"
            "Instructions:\n"
            "1. Work section by section.\n"
            "2. For each significant section, produce one or more notes.\n"
            "3. Assign the correct note_type: summary, flag, quote, or cross_ref.\n"
            "4. For flag notes, assign severity: high, medium, or low.\n"
            "5. For quote notes, reproduce the exact text verbatim.\n"
            "6. Order notes by page_index ascending.\n"
            "7. Skip boilerplate (cause title, court stamp, standard prayer language).\n\n"
            f"## Document Text\n\n{_truncate_doc(document_text, _model)}"
        )

    result: GeneratedNotes = _chat(
        _model, prompt, GeneratedNotes,
        system=load_skills_file(_DIR / "skills.md"),
        temperature=_temp,
        _label="note_builder",
    )

    log.info(
        "Note Builder Agent done | notes=%d | mode=%s",
        len(result.notes), "analysis" if analysis_mode else "legacy"
    )
    return result
