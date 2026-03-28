"""
drafter/agent.py
~~~~~~~~~~~~~~~~
Drafting Agent — Template Renderer (no LLM call).

Converts the Judge's DraftCourtOrder into jurisdiction-appropriate formal court
order prose using Python string templates. This eliminates one fast-model LLM
call while preserving the structured FormalCourtOrder output format.

Public API:
    run_drafter(model, case_title, forum, jurisdiction_style, draft_order)
        -> FormalCourtOrder
"""

from __future__ import annotations

import logging
from datetime import datetime

from .schema import FormalCourtOrder
from ..judge.schema import DraftCourtOrder

log = logging.getLogger(__name__)

# Jurisdiction-specific header templates
_HEADERS = {
    "indian_high_court": (
        "IN THE HIGH COURT OF JUDICATURE\n"
        "{forum}\n"
        "WRIT PETITION (CIVIL) NO. ___ OF ____"
    ),
    "supreme_court": (
        "IN THE SUPREME COURT OF INDIA\n"
        "CIVIL APPELLATE JURISDICTION\n"
        "CIVIL APPEAL NO. ___ OF ____"
    ),
    "district_court": (
        "IN THE COURT OF THE DISTRICT JUDGE\n"
        "{forum}\n"
        "CIVIL SUIT NO. ___ OF ____"
    ),
}

_CORAM_TEMPLATE = "HON'BLE MR. JUSTICE ___"

_SIGNATURE_TEMPLATES = {
    "indian_high_court": "Sd/-\n(___)\nJUDGE",
    "supreme_court": "Sd/-\n(___)\nJUSTICE",
    "district_court": "Sd/-\n(___)\nDISTRICT JUDGE",
}


def _format_date() -> str:
    """Return today's date in Indian court format, e.g. '24th March, 2026'."""
    now = datetime.now()
    day = now.day
    suffix = {1: "st", 2: "nd", 3: "rd"}.get(day if day <= 20 else day % 10, "th")
    return f"{day}{suffix} {now.strftime('%B, %Y')}"


def _build_body(draft_order: DraftCourtOrder) -> str:
    """
    Compose the full prose body of the court order from the Judge's structured output.
    """
    parts: list[str] = []

    # Appearances
    parts.append("Counsel for the Petitioner: ___\nCounsel for the Respondent: ___\n")

    # How the matter came up
    parts.append(
        f"This {_petition_type(draft_order.case_title)} came up for hearing and was heard "
        "at length. Upon consideration of the submissions advanced by the learned counsel "
        "appearing on behalf of the respective parties, and on perusal of the record, "
        "the following order is passed.\n"
    )

    # Background facts
    if draft_order.background_facts:
        parts.append("BACKGROUND FACTS\n\n" + draft_order.background_facts + "\n")

    # Per-issue reasoning
    if draft_order.reasoned_decisions:
        parts.append("ISSUES AND ANALYSIS\n")
        for i, rd in enumerate(draft_order.reasoned_decisions, 1):
            parts.append(
                f"{i}. Issue {rd.issue_id}: {rd.issue_statement}\n\n"
                f"   Rule: {rd.rule}\n\n"
                f"   Analysis: {rd.analysis}\n\n"
                f"   Conclusion: {rd.conclusion}\n"
            )

    # Final disposition
    if draft_order.final_order:
        parts.append("ORDER\n\n" + draft_order.final_order)

    return "\n".join(parts)


def _build_operative_portion(draft_order: DraftCourtOrder) -> str:
    """Extract or construct the operative clauses from the final_order."""
    return draft_order.final_order or "(See order above)"


def _petition_type(case_title: str) -> str:
    """Guess the petition type from the case title for the recitals line."""
    title_lower = case_title.lower()
    if "writ" in title_lower:
        return "Writ Petition"
    if "appeal" in title_lower:
        return "Appeal"
    if "petition" in title_lower:
        return "Petition"
    return "matter"


def run_drafter(
    model: str,
    case_title: str,
    forum: str,
    jurisdiction_style: str,
    draft_order: DraftCourtOrder,
) -> FormalCourtOrder:
    """
    Format a DraftCourtOrder into jurisdiction-appropriate court order prose.

    This is a pure Python template renderer — no LLM call is made.

    Args:
        model:               Ignored (no LLM call). Retained for API compatibility.
        case_title:          Human-readable case name
        forum:               Court name/location, e.g. "High Court of Delhi at New Delhi"
        jurisdiction_style:  "indian_high_court" | "supreme_court" | "district_court" | "custom"
        draft_order:         The Judge Agent's DraftCourtOrder

    Returns:
        FormalCourtOrder with cause_title, coram, body, operative_portion, and signature_block.
    """
    log.info(
        "Drafting Agent (template) | case=%r | forum=%r | style=%s",
        case_title, forum, jurisdiction_style,
    )

    style = jurisdiction_style if jurisdiction_style in _HEADERS else "indian_high_court"
    header_tmpl = _HEADERS[style]
    _forum = forum or case_title

    cause_title = header_tmpl.format(forum=_forum)
    coram = _CORAM_TEMPLATE
    date = _format_date()
    body = _build_body(draft_order)
    operative = _build_operative_portion(draft_order)
    sig = _SIGNATURE_TEMPLATES.get(style, _SIGNATURE_TEMPLATES["indian_high_court"])

    result = FormalCourtOrder(
        jurisdiction_style=style,
        cause_title=cause_title,
        coram=coram,
        date=date,
        petitioner_counsel=None,
        respondent_counsel=None,
        body=body,
        operative_portion=operative,
        signature_block=sig,
    )

    log.info(
        "Drafting Agent done | style=%s | body=%d chars | operative=%d chars",
        result.jurisdiction_style,
        len(result.body),
        len(result.operative_portion),
    )
    return result
