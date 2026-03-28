"""citations_extractor/agent.py — Citations Extractor Agent."""
from __future__ import annotations
import logging
from .schema import ExtractedCitations
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_citations_extractor(model: str, document_text: str) -> ExtractedCitations:
    _model = _resolve_model("fast", model)
    log.info("Citations Extractor | model=%s | text_len=%d", _model, len(document_text))
    prompt = f"""You are a legal citation analyst. Extract every legal citation from the court document below.

A citation includes: case names (e.g. "Maneka Gandhi v. Union of India, AIR 1978 SC 597"),
statutes and sections (e.g. "Section 116 of the DMC Act, 1957"), and procedural rules.

For each citation:
- Record it exactly as written (do not paraphrase)
- Classify as: case / statute / rule / other
- Note the page number from [PAGE N] markers
- Note the node_id from [§ node_id] markers if present
- Write one sentence on how it is used in context
- Set verbatim_found=true if the exact string appears in the text

Deduplicate: if the same citation appears multiple times, include it once with the first page_index.

## Document Text

{_truncate_doc(document_text, _model)}"""

    result = _chat(_model, prompt, ExtractedCitations, temperature=0, _label="citations_extractor")
    log.info("Citations Extractor done | citations=%d", len(result.citations))
    return result
