"""issues_extractor/agent.py — Issues Extractor Agent."""
from __future__ import annotations
import logging
from .schema import ExtractedIssues
from ...shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_issues_extractor(
    model: str,
    document_text: str,
    facts: list[dict] | None = None,
    citations: list[dict] | None = None,
) -> ExtractedIssues:
    _model = _resolve_model("balanced", model)
    log.info("Issues Extractor | model=%s | facts=%d | citations=%d",
             _model, len(facts or []), len(citations or []))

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

    prompt = f"""You are a senior advocate. Identify and frame every legal issue in dispute in this court document.

Frame each issue as a neutral question beginning with "Whether...".
Classify each as: jurisdictional / substantive / procedural / limitation / other.
For each issue, summarise each party's position in one sentence.
List the key citations that bear on each issue.
{facts_block}{citations_block}

## Document Text

{_truncate_doc(document_text, _model)}"""

    result = _chat(_model, prompt, ExtractedIssues, temperature=0, _label="issues_extractor")
    log.info("Issues Extractor done | issues=%d", len(result.issues))
    return result
