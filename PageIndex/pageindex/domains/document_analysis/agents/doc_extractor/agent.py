"""
doc_extractor/agent.py
~~~~~~~~~~~~~~~~~~~~~~
Combined Document Extractor — replaces four separate LLM passes with one.

Extracts in a single fast-model call:
  - Plaint metadata (court, parties, CoA, jurisdiction, limitation, verification)
  - All factual claims
  - All legal citations
  - All prayers for relief

The Issues Extractor (Pass 2) remains a separate reasoning step fed by this output.

Public API:
    run_doc_extractor(model, document_text) -> DocExtractorOutput
"""
from __future__ import annotations
import logging
from .schema import DocExtractorOutput
from pageindex.shared.llm import _chat, _resolve_model, _truncate_doc

log = logging.getLogger(__name__)


def run_doc_extractor(model: str, document_text: str) -> DocExtractorOutput:
    """
    Extract plaint metadata, facts, citations, and prayers in a single LLM call.

    Args:
        model:         LiteLLM model string (fast tier used)
        document_text: Full plain-text content with [PAGE N] and [§ node_id] markers

    Returns:
        DocExtractorOutput with plaint, facts, citations, and prayers
    """
    _model = _resolve_model("fast", model)
    log.info("Doc Extractor | model=%s | text_len=%d", _model, len(document_text))

    prompt = f"""You are a legal document parser specialised in Indian court documents.

Extract ALL of the following from the document in a single pass. If a field is not present, leave it null or empty — do not invent details.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PART A — PLAINT STRUCTURE (plaint field)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
plaint_metadata:
  - court: name, location, and tier (Supreme Court / High Court / District Court / Tribunal / Other)
  - plaintiffs: full name, relative_name (S/o, D/o, W/o, Karta of), age, address, special_status
  - defendants: same fields as plaintiffs

case_body:
  - background_facts: for each numbered paragraph in the body, paragraph_number + one-sentence summary
  - cause_of_action: description, date_arose (ISO), is_continuing_breach
  - jurisdiction_and_valuation: territorial_grounds, pecuniary_valuation_inr, court_fee_paid_inr
  - limitation: is_within_limitation, exemption_claimed_grounds

relief_and_verification:
  - prayers: prayer_type (recovery/injunction/declaration/specific_performance/other), description, monetary_value_inr
  - relinquished_claims: has_relinquished, relinquished_amount_inr, reason
  - verification: verified_by, place_of_verification, date_of_verification, paragraphs_true_to_knowledge, paragraphs_true_to_belief

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PART B — FACTS (facts field)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Extract every discrete factual claim. A fact is an objective, verifiable assertion about events,
dates, parties, properties, amounts, or actions. Do NOT include legal arguments or prayers.
For each fact:
  - statement: one standalone sentence
  - page_index: from [PAGE N] markers
  - node_id: from [§ node_id] markers if present
  - party: Petitioner / Respondent / Court / General

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PART C — CITATIONS (citations field)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Extract every legal citation. Include case names, statutes, sections, and procedural rules.
For each citation:
  - citation: exactly as written
  - type: case / statute / rule / other
  - page_index: from [PAGE N] markers
  - node_id: from [§ node_id] markers if present
  - context: one sentence on how it is used
  - verbatim_found: true if the string appears verbatim
  Deduplicate: if the same citation appears multiple times, include it once with the first page.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
PART D — PRAYERS (prayers field)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Extract every prayer for relief — specific requests asking the court to act.
For each prayer:
  - relief_sought: as stated or closely paraphrased
  - party: which party seeks it
  - legal_basis: the legal issue or provision, if identifiable
  - interim: true for urgent reliefs (stay, injunction, interim order)
  - page_index: from [PAGE N] markers

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

## Document Text

{_truncate_doc(document_text, _model)}"""

    result = _chat(_model, prompt, DocExtractorOutput, temperature=0, _label="doc_extractor")
    log.info(
        "Doc Extractor done | plaintiffs=%d | defendants=%d | facts=%d | citations=%d | prayers=%d",
        len(result.plaint.plaint_metadata.plaintiffs),
        len(result.plaint.plaint_metadata.defendants),
        len(result.facts),
        len(result.citations),
        len(result.prayers),
    )
    return result
