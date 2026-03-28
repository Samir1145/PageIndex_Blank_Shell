"""facts_extractor/agent.py — Facts Extractor Agent."""
from __future__ import annotations
import logging
from .schema import ExtractedFacts
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_facts_extractor(model: str, document_text: str) -> ExtractedFacts:
    _model = _resolve_model("fast", model)
    log.info("Facts Extractor | model=%s | text_len=%d", _model, len(document_text))
    prompt = f"""You are a legal document analyst. Extract every discrete factual claim from the court document below.

A factual claim is an objective, verifiable assertion about events, dates, parties, properties, amounts, or actions.
Do NOT include legal arguments, interpretations, or prayers for relief — only facts.

For each fact:
- Write it as a single standalone sentence
- Record the page number (use [PAGE N] markers)
- Record the node_id if a [§ node_id | ...] marker precedes the section
- Identify which party asserts this fact (Petitioner / Respondent / Court / General)

## Document Text

{_truncate_doc(document_text, _model)}"""

    result = _chat(_model, prompt, ExtractedFacts, temperature=0, _label="facts_extractor")
    log.info("Facts Extractor done | facts=%d", len(result.facts))
    return result
