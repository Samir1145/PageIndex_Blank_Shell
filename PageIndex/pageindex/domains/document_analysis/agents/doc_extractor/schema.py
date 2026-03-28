"""doc_extractor/schema.py — Combined extraction schema (replaces 4 separate agents)."""
from __future__ import annotations
from pydantic import BaseModel, Field

# Re-use leaf models from the individual extractor schemas so that the saved
# JSON blobs remain identical to what save_document_analysis() already expects.
from ..plaint_extractor.schema import ExtractedPlaint
from ..facts_extractor.schema import DocumentFact
from pageindex.domains.legal_adjudication.agents.citations_extractor.schema import DocumentCitation
from ..prayers_extractor.schema import DocumentPrayer


class DocExtractorOutput(BaseModel):
    """
    Single-call output that replaces four separate LLM passes:
      - Plaint Extractor   (Pass 0)
      - Facts Extractor    (Pass 1)
      - Citations Extractor (Pass 2)
      - Prayers Extractor  (Pass 4)

    Issues Extractor (Pass 3) remains separate because it involves
    reasoning/framing, not verbatim extraction, and benefits from seeing
    the structured facts + citations produced here as dense input.
    """

    plaint: ExtractedPlaint = Field(
        default_factory=ExtractedPlaint,
        description="Structured court, party, cause-of-action, jurisdiction, limitation, and verification data.",
    )
    facts: list[DocumentFact] = Field(
        default_factory=list,
        description="All discrete factual claims, ordered by page_index.",
    )
    citations: list[DocumentCitation] = Field(
        default_factory=list,
        description="All legal citations, ordered by page_index.",
    )
    prayers: list[DocumentPrayer] = Field(
        default_factory=list,
        description="All prayers for relief, in order of appearance.",
    )
