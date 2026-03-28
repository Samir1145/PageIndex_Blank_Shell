"""prayers_extractor/agent.py — Prayers Extractor Agent."""
from __future__ import annotations
import logging
from .schema import ExtractedPrayers
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_prayers_extractor(
    model: str,
    document_text: str,
    issues: list[dict] | None = None,
) -> ExtractedPrayers:
    _model = _resolve_model("fast", model)
    log.info("Prayers Extractor | model=%s | issues=%d", _model, len(issues or []))

    issues_block = ""
    if issues:
        issues_block = "\n\n## Identified Issues (for mapping prayers to issues)\n" + "\n".join(
            f"- {i.get('issue_statement', '')}" for i in issues
        )

    prompt = f"""You are a legal analyst. Extract every prayer for relief from this court document.

A prayer is a specific request asking the court to do something (quash an order, grant a stay, award compensation, etc.).
For each prayer:
- State the relief sought exactly as written or closely paraphrased
- Identify which party seeks it
- Map it to the relevant legal issue if possible
- Mark interim=true for urgent reliefs (stay, injunction, interim order)
- Record the page number from [PAGE N] markers
{issues_block}

## Document Text

{_truncate_doc(document_text, _model)}"""

    result = _chat(_model, prompt, ExtractedPrayers, temperature=0, _label="prayers_extractor")
    log.info("Prayers Extractor done | prayers=%d", len(result.prayers))
    return result
