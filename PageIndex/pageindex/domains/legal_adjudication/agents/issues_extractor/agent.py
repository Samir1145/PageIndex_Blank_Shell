"""issues_extractor/agent.py — Issues Extractor Agent."""
from __future__ import annotations
import json
import logging
from .schema import ExtractedIssues
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_issues_extractor(
    model: str,
    document_text: str = "",
    facts: list[dict] | None = None,
    citations: list[dict] | None = None,
    plaint: dict | None = None,
) -> ExtractedIssues:
    """
    Frame every legal issue in dispute.

    When facts, citations, and plaint are provided (2-pass analysis mode), the
    document_text is NOT injected — the structured data is a denser, cheaper input.
    When called without pre-extracted data (legacy mode), document_text is used.

    Args:
        model:         LiteLLM model string
        document_text: Full plain-text content (only used in legacy / fallback mode)
        facts:         Pre-extracted fact dicts from DocExtractorOutput
        citations:     Pre-extracted citation dicts from DocExtractorOutput
        plaint:        Pre-extracted plaint dict (background_facts, parties, CoA)
    """
    _model = _resolve_model("balanced", model)
    json_only = bool(facts or citations or plaint)
    log.info(
        "Issues Extractor | model=%s | json_only=%s | facts=%d | citations=%d",
        _model, json_only, len(facts or []), len(citations or []),
    )

    if json_only:
        # ── 2-pass mode: structured JSON input, no raw document text ──────────
        context_parts: list[str] = []

        # Parties + background from plaint
        if plaint:
            pm = plaint.get("plaint_metadata", {})
            plaintiffs = [p.get("name", "") for p in pm.get("plaintiffs", []) if p.get("name")]
            defendants = [d.get("name", "") for d in pm.get("defendants", []) if d.get("name")]
            if plaintiffs or defendants:
                context_parts.append(
                    "## Parties\n"
                    + (f"Petitioner(s): {', '.join(plaintiffs)}\n" if plaintiffs else "")
                    + (f"Respondent(s): {', '.join(defendants)}\n" if defendants else "")
                )
            cb = plaint.get("case_body", {})
            coa = cb.get("cause_of_action", {})
            if coa.get("description"):
                context_parts.append(f"## Cause of Action\n{coa['description']}")
            bg = cb.get("background_facts", [])
            if bg:
                bg_lines = "\n".join(
                    f"  ¶{f.get('paragraph_number', '?')}: {f.get('summary', '')}"
                    for f in bg[:30]
                )
                context_parts.append(f"## Background Facts (from plaint)\n{bg_lines}")

        if facts:
            facts_lines = "\n".join(
                f"  [{f.get('party', 'General')}] p.{f.get('page_index', '?')}: {f.get('statement', '')}"
                for f in facts[:80]
            )
            context_parts.append(f"## Extracted Facts\n{facts_lines}")

        if citations:
            cit_lines = "\n".join(
                f"  [{c.get('type', 'other')}] {c.get('citation', '')} — {c.get('context', '')}"
                for c in citations[:50]
            )
            context_parts.append(f"## Legal Citations\n{cit_lines}")

        context_block = "\n\n".join(context_parts)
        prompt = f"""You are a senior advocate. Based on the structured document data below, identify and frame every legal issue in dispute.

Frame each issue as a neutral question beginning with "Whether...".
Classify each as: jurisdictional / substantive / procedural / limitation / other.
For each issue, summarise each party's position in one sentence.
List the key citations that bear on each issue.

{context_block}"""

    else:
        # ── Legacy mode: full document text ───────────────────────────────────
        facts_block = ""
        if facts:
            facts_block = "\n\n## Pre-extracted Facts\n" + "\n".join(
                f"- [{f.get('party','General')}] p.{f.get('page_index','?')}: {f.get('statement','')}"
                for f in facts[:60]
            )
        citations_block = ""
        if citations:
            citations_block = "\n\n## Pre-extracted Citations\n" + "\n".join(
                f"- [{c.get('type','other')}] {c.get('citation','')}"
                for c in citations[:40]
            )
        prompt = (
            "You are a senior advocate. Identify and frame every legal issue in dispute in this court document.\n\n"
            "Frame each issue as a neutral question beginning with \"Whether...\".\n"
            "Classify each as: jurisdictional / substantive / procedural / limitation / other.\n"
            "For each issue, summarise each party's position in one sentence.\n"
            "List the key citations that bear on each issue."
            f"{facts_block}{citations_block}\n\n"
            f"## Document Text\n\n{_truncate_doc(document_text, _model)}"
        )

    result = _chat(_model, prompt, ExtractedIssues, temperature=0, _label="issues_extractor")
    log.info("Issues Extractor done | issues=%d", len(result.issues))
    return result
