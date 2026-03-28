"""plaint_extractor/agent.py — Plaint Extractor Agent (Pass 0)."""
from __future__ import annotations
import logging
from .schema import ExtractedPlaint
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_plaint_extractor(model: str, document_text: str) -> ExtractedPlaint:
    """
    Extract structured plaint metadata from a court document.

    Captures court identity, party details (name, age, address, special status),
    cause of action, jurisdiction/valuation, limitation, prayers, relinquished
    claims, and verification — all fields specific to Indian court plaints.

    Args:
        model:         LiteLLM model string (fast tier used)
        document_text: Full plain-text content of the document

    Returns:
        ExtractedPlaint
    """
    _model = _resolve_model("fast", model)
    log.info("Plaint Extractor | model=%s | text_len=%d", _model, len(document_text))

    prompt = f"""You are a legal document parser specialised in Indian court plaints and petitions.

Extract the structured information below from the court document. If a field is not present or cannot be determined, leave it null. Do not invent or infer details not explicitly stated.

### What to extract

**plaint_metadata**
- `court`: name, location, and tier of the court (Supreme Court / High Court / District Court / Tribunal / Other)
- `plaintiffs`: for each plaintiff/petitioner — full name, relative name (S/o, D/o, W/o, Karta of), age, address, any special legal status
- `defendants`: same structure for each defendant/respondent

**case_body**
- `background_facts`: for each numbered paragraph in the body of the plaint, a one-sentence summary of the factual claim made in that paragraph
- `cause_of_action`: what the cause of action is, when it arose (ISO date if determinable), whether it is a continuing cause of action
- `jurisdiction_and_valuation`: territorial basis for jurisdiction, pecuniary valuation of the suit in INR, court fee paid in INR
- `limitation`: whether the suit is stated to be within limitation, any Section 5 exemption or grounds claimed

**relief_and_verification**
- `prayers`: each specific relief sought — classify as recovery / injunction / declaration / specific_performance / other; include the monetary amount in INR if stated
- `relinquished_claims`: whether the plaintiff has relinquished any part of the claim for court-fee purposes, amount, and reason
- `verification`: who verified, place, date, which paragraphs are stated as true to knowledge vs belief

## Document Text

{_truncate_doc(document_text, _model)}"""

    result = _chat(_model, prompt, ExtractedPlaint, temperature=0, _label="plaint_extractor")
    log.info(
        "Plaint Extractor done | plaintiffs=%d | defendants=%d | bg_facts=%d | prayers=%d",
        len(result.plaint_metadata.plaintiffs),
        len(result.plaint_metadata.defendants),
        len(result.case_body.background_facts),
        len(result.relief_and_verification.prayers),
    )
    return result
