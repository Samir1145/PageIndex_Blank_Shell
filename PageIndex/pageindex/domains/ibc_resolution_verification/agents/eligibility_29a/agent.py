"""
eligibility_29a/agent.py — Section 29A Eligibility Verification Agent
=====================================================================
Verifies whether a resolution applicant is eligible under Section 29A of IBC 2016.

Usage:
    result = await run_section_29a_check(
        model="anthropic/claude-sonnet-4-6",
        corporate_debtor_name="ABC Ltd",
        applicant_name="XYZ Consortium",
        applicant_type="corporate",
        information_memorandum_text="...",
        resolution_plan_text="...",
        extra_context={...}
    )
"""

import instructor
from pydantic import BaseModel, Field
from typing import Literal, Optional, List
import logging
import litellm
from pathlib import Path

log = logging.getLogger(__name__)

# Import the schema from insolvency_verifier
from ..insolvency_verifier.schema import (
    Section29ACheck,
    ApplicantProfile,
    Section29AReport,
)


class EligibilityCheckOutput(BaseModel):
    """Structured output for Section 29A eligibility check."""

    corporate_debtor_name: str
    applicant_name: str
    is_eligible: bool = Field(
        description="Overall eligibility - True if NO disqualifications found"
    )

    individual_checks: List[Section29ACheck] = Field(
        default_factory=list,
        description="Each disqualification criterion check"
    )

    summary_disqualifications: List[str] = Field(
        default_factory=list,
        description="List of violated criterion codes"
    )

    red_flags: List[str] = Field(
        default_factory=list,
        description="Concerns requiring deeper review"
    )

    confidence_score: int = Field(
        ge=0, le=100,
        description="Overall confidence in assessment"
    )

    recommendation: Literal["eligible", "ineligible", "review_required"] = "review_required"

    applicant_profile: Optional[ApplicantProfile] = None

    # Additional notes
    document_gaps: List[str] = Field(
        default_factory=list,
        description="Information gaps in submitted documents"
    )

    # Pre-pack specific
    is_pre_pack: bool = False
    pre_pack_modifications_noted: Optional[bool] = None


# Initialize instructor client for structured outputs
_instructor_client = instructor.from_litellm(litellm.completion)


async def run_section_29a_check(
    model: str,
    corporate_debtor_name: str,
    applicant_name: str,
    applicant_type: Literal["individual", "corporate", "LLP", "foreign", "consortium", "other"],
    information_memorandum_text: str,
    resolution_plan_text: str,
    insolvency_type: Literal["cirp", "pre_pack"] = "cirp",
    extra_context: Optional[dict] = None,
    system_skills: Optional[str] = None,
) -> Section29AReport:
    """
    Run Section 29A eligibility verification on a resolution applicant.

    Args:
        model: LLM model to use (e.g., "anthropic/claude-sonnet-4-6")
        corporate_debtor_name: Name of the corporate debtor
        applicant_name: Name of the resolution applicant
        applicant_type: Type of applicant
        information_memorandum_text: Full text of IM
        resolution_plan_text: Full text of resolution plan
        insolvency_type: "cirp" or "pre_pack"
        extra_context: Additional context (RP name, dates, etc.)
        system_skills: System prompt (skills.md content)

    Returns:
        Section29AReport with full eligibility analysis
    """

    # Load prompts
    skills_path = Path(__file__).parent / "skills.md"
    task_path = Path(__file__).parent / "task.md"

    if system_skills:
        skills = system_skills
    elif skills_path.exists():
        skills = skills_path.read_text()
    else:
        skills = "You are a Section 29A eligibility specialist under IBC 2016."

    # Load and format task template
    if task_path.exists():
        task_template = task_path.read_text()
    else:
        # Fallback template
        task_template = """
Analyze the resolution applicant's eligibility under Section 29A IBC 2016.

Corporate Debtor: {corporate_debtor_name}
Applicant: {applicant_name}
Type: {applicant_type}
Insolvency Type: {insolvency_type}

Information Memorandum:
{information_memorandum_text}

Resolution Plan:
{resolution_plan_text}

Provide detailed analysis per Section 29A criteria.
"""

    # Format the task
    extra = extra_context or {}

    # Truncate documents if too long
    max_doc_len = 15000  # characters per document
    im_truncated = information_memorandum_text[:max_doc_len] + (
        "... [truncated]" if len(information_memorandum_text) > max_doc_len else ""
    )
    rp_truncated = resolution_plan_text[:max_doc_len] + (
        "... [truncated]" if len(resolution_plan_text) > max_doc_len else ""
    )

    task = task_template.format(
        corporate_debtor_name=corporate_debtor_name,
        applicant_name=applicant_name,
        applicant_type=applicant_type,
        insolvency_type=insolvency_type,
        information_memorandum_text=im_truncated,
        resolution_plan_text=rp_truncated,
        cirp_date=extra.get("cirp_date", "Not specified"),
        rp_name=extra.get("rp_name", "Not specified"),
        applicant_address=extra.get("applicant_address", "Not specified"),
        applicant_constitution=extra.get("applicant_constitution", "Not specified"),
    )

    log.info(
        "Running Section 29A eligibility check | cd=%s | applicant=%s | model=%s",
        corporate_debtor_name, applicant_name, model
    )

    try:
        # Run the LLM call with structured output
        result = await _instructor_client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": skills},
                {"role": "user", "content": task},
            ],
            response_model=EligibilityCheckOutput,
            temperature=0,  # Deterministic for eligibility
            max_retries=2,
        )

        log.info(
            "Section 29A check complete | eligible=%s | confidence=%s | disqualifications=%d",
            result.is_eligible,
            result.confidence_score,
            len(result.summary_disqualifications)
        )

        # Convert to the standard report format
        report = Section29AReport(
            corporate_debtor_name=result.corporate_debtor_name,
            applicant_name=result.applicant_name,
            is_eligible=result.is_eligible,
            individual_checks=result.individual_checks,
            summary_disqualifications=result.summary_disqualifications,
            red_flags=result.red_flags,
            confidence_score=result.confidence_score,
            recommendation=result.recommendation,
        )

        return report

    except Exception as e:
        log.error("Section 29A eligibility check failed: %s", str(e))
        # Return a fallback report indicating failure
        return Section29AReport(
            corporate_debtor_name=corporate_debtor_name,
            applicant_name=applicant_name,
            is_eligible=False,
            individual_checks=[],
            summary_disqualifications=["VERIFICATION_FAILED"],
            red_flags=[f"Eligibility check failed: {str(e)}"],
            confidence_score=0,
            recommendation="review_required",
        )


def run_section_29a_check_sync(
    model: str,
    corporate_debtor_name: str,
    applicant_name: str,
    applicant_type: Literal["individual", "corporate", "LLP", "foreign", "consortium", "other"],
    information_memorandum_text: str,
    resolution_plan_text: str,
    insolvency_type: Literal["cirp", "pre_pack"] = "cirp",
    extra_context: Optional[dict] = None,
    system_skills: Optional[str] = None,
) -> Section29AReport:
    """Synchronous wrapper for the async function."""
    import asyncio
    return asyncio.run(run_section_29a_check(
        model=model,
        corporate_debtor_name=corporate_debtor_name,
        applicant_name=applicant_name,
        applicant_type=applicant_type,
        information_memorandum_text=information_memorandum_text,
        resolution_plan_text=resolution_plan_text,
        insolvency_type=insolvency_type,
        extra_context=extra_context,
        system_skills=system_skills,
    ))


# ═══════════════════════════════════════════════════════════════════════════════
# Helper functions for specific checks
# ═══════════════════════════════════════════════════════════════════════════════

def extract_applicant_profile(resolution_plan_text: str) -> dict:
    """
    Extract applicant profile information from resolution plan.
    Returns a dict with applicant details for pre-population.
    """
    # This could be a separate lightweight extraction call
    # For now, return empty dict - the main agent will extract
    return {}


def check_consortium_eligibility(
    model: str,
    consortium_members: List[str],
    information_memorandum_text: str,
    resolution_plan_text: str,
) -> dict:
    """
    Check eligibility for each member of a consortium.
    Returns dict with per-member eligibility results.
    """
    results = {}
    for member in consortium_members:
        # Run individual check for each member
        result = run_section_29a_check_sync(
            model=model,
            corporate_debtor_name="N/A (consortium member)",
            applicant_name=member,
            applicant_type="corporate",
            information_memorandum_text=information_memorandum_text,
            resolution_plan_text=resolution_plan_text,
        )
        results[member] = result

    return {
        "member_results": results,
        "all_eligible": all(r.is_eligible for r in results.values()),
        "ineligible_members": [
            name for name, r in results.items() if not r.is_eligible
        ]
    }


# Export
__all__ = [
    "run_section_29a_check",
    "run_section_29a_check_sync",
    "check_consortium_eligibility",
    "EligibilityCheckOutput",
]
