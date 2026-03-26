"""
reg38_compliance/agent.py — Regulation 38 Compliance Verification Agent
======================================================================
Verifies whether a resolution plan contains all mandatory contents
as required by Regulation 38 of IBBI (IRP) Regulations, 2016.

Usage:
    result = await run_reg38_compliance_check(
        model="anthropic/claude-sonnet-4-6",
        corporate_debtor_name="ABC Ltd",
        resolution_applicant_name="XYZ Consortium",
        information_memorandum_text="...",
        resolution_plan_text="...",
    )
"""

import instructor
from pydantic import BaseModel, Field
from typing import Literal, Optional, List
import logging
import litellm
from pathlib import Path

log = logging.getLogger(__name__)

# Import schemas
from ..insolvency_verifier.schema import (
    Reg38MandatoryContent,
    ManagementChangeProposal,
    PaymentProposal,
    ImplementationTimeline,
    Reg38ComplianceReport,
)


class Reg38ComplianceOutput(BaseModel):
    """Structured output for Regulation 38 compliance check."""

    corporate_debtor_name: str
    resolution_applicant_name: str

    overall_compliance_score: int = Field(ge=0, le=100)

    mandatory_contents: List[Reg38MandatoryContent] = Field(
        default_factory=list,
        description="All Reg 38 mandatory content checks"
    )

    # Specific extracted details
    management_change: Optional[ManagementChangeProposal] = None
    payment_proposals: List[PaymentProposal] = Field(default_factory=list)
    implementation_timeline: Optional[ImplementationTimeline] = None
    source_of_funds: Optional[str] = None

    # Critical requirements flags
    has_management_change: bool = False
    has_implementation_timeline: bool = False
    has_source_of_funds: bool = False
    has_feasibility_assessment: bool = False

    # Payment requirements
    operational_creditors_payment_status: Literal[
        "full", "partial_with_waiver", "partial", "none", "not_specified"
    ] = "not_specified"
    financial_creditors_payment_status: Literal[
        "better_than_liquidation", "equal_to_liquidation",
        "less_than_liquidation", "not_specified"
    ] = "not_specified"

    # Issues
    missing_requirements: List[str] = Field(default_factory=list)
    critical_gaps: List[str] = Field(default_factory=list)
    consistency_issues: List[str] = Field(default_factory=list)

    # Recommendation
    recommendation: Literal["compliant", "non_compliant", "partial_compliant"] = "partial_compliant"

    # Pre-pack specific
    is_pre_pack: bool = False
    pre_pack_requirements_met: Optional[bool] = None


# Initialize instructor client
_instructor_client = instructor.from_litellm(litellm.completion)


async def run_reg38_compliance_check(
    model: str,
    corporate_debtor_name: str,
    resolution_applicant_name: str,
    information_memorandum_text: str,
    resolution_plan_text: str,
    insolvency_type: Literal["cirp", "pre_pack"] = "cirp",
    liquidation_value: Optional[float] = None,
    extra_context: Optional[dict] = None,
    system_skills: Optional[str] = None,
) -> Reg38ComplianceReport:
    """
    Run Regulation 38 compliance verification on a resolution plan.

    Args:
        model: LLM model to use
        corporate_debtor_name: Name of the corporate debtor
        resolution_applicant_name: Name of the resolution applicant
        information_memorandum_text: Full text of IM
        resolution_plan_text: Full text of resolution plan
        insolvency_type: "cirp" or "pre_pack"
        liquidation_value: Calculated liquidation value for comparison
        extra_context: Additional context
        system_skills: System prompt override

    Returns:
        Reg38ComplianceReport with full compliance analysis
    """

    # Load prompts
    skills_path = Path(__file__).parent / "skills.md"
    task_path = Path(__file__).parent / "task.md"

    if system_skills:
        skills = system_skills
    elif skills_path.exists():
        skills = skills_path.read_text()
    else:
        skills = "You are a Regulation 38 compliance specialist under IBC 2016."

    # Load task template
    if task_path.exists():
        task_template = task_path.read_text()
    else:
        task_template = """
Verify Regulation 38 compliance for the following resolution plan.

Corporate Debtor: {corporate_debtor_name}
Applicant: {resolution_applicant_name}
Type: {insolvency_type}

Information Memorandum:
{information_memorandum_text}

Resolution Plan:
{resolution_plan_text}

Provide detailed compliance analysis.
"""

    # Truncate documents
    max_doc_len = 20000
    im_truncated = information_memorandum_text[:max_doc_len] + (
        "... [truncated]" if len(information_memorandum_text) > max_doc_len else ""
    )
    rp_truncated = resolution_plan_text[:max_doc_len] + (
        "... [truncated]" if len(resolution_plan_text) > max_doc_len else ""
    )

    task = task_template.format(
        corporate_debtor_name=corporate_debtor_name,
        resolution_applicant_name=resolution_applicant_name,
        insolvency_type=insolvency_type,
        information_memorandum_text=im_truncated,
        resolution_plan_text=rp_truncated,
        liquidation_value=liquidation_value or "Not provided",
    )

    log.info(
        "Running Reg 38 compliance check | cd=%s | applicant=%s | model=%s",
        corporate_debtor_name, resolution_applicant_name, model
    )

    try:
        result = await _instructor_client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": skills},
                {"role": "user", "content": task},
            ],
            response_model=Reg38ComplianceOutput,
            temperature=0,
            max_retries=2,
        )

        log.info(
            "Reg 38 check complete | score=%s | recommendation=%s | critical_gaps=%d",
            result.overall_compliance_score,
            result.recommendation,
            len(result.critical_gaps)
        )

        # Convert to standard report format
        report = Reg38ComplianceReport(
            corporate_debtor_name=result.corporate_debtor_name,
            resolution_applicant_name=result.resolution_applicant_name,
            overall_compliance_score=result.overall_compliance_score,
            mandatory_contents=result.mandatory_contents,
            management_change=result.management_change,
            payment_proposals=result.payment_proposals,
            implementation_timeline=result.implementation_timeline,
            has_management_change=result.has_management_change,
            has_implementation_timeline=result.has_implementation_timeline,
            has_source_of_funds=result.has_source_of_funds,
            has_feasibility_assessment=result.has_feasibility_assessment,
            operational_creditors_payment_status=result.operational_creditors_payment_status,
            financial_creditors_payment_status=result.financial_creditors_payment_status,
            missing_requirements=result.missing_requirements,
            critical_gaps=result.critical_gaps,
            recommendation=result.recommendation,
        )

        return report

    except Exception as e:
        log.error("Reg 38 compliance check failed: %s", str(e))
        return Reg38ComplianceReport(
            corporate_debtor_name=corporate_debtor_name,
            resolution_applicant_name=resolution_applicant_name,
            overall_compliance_score=0,
            mandatory_contents=[],
            missing_requirements=["VERIFICATION_FAILED"],
            critical_gaps=[f"Compliance check failed: {str(e)}"],
            recommendation="non_compliant",
        )


def run_reg38_compliance_check_sync(
    model: str,
    corporate_debtor_name: str,
    resolution_applicant_name: str,
    information_memorandum_text: str,
    resolution_plan_text: str,
    insolvency_type: Literal["cirp", "pre_pack"] = "cirp",
    liquidation_value: Optional[float] = None,
    extra_context: Optional[dict] = None,
    system_skills: Optional[str] = None,
) -> Reg38ComplianceReport:
    """Synchronous wrapper."""
    import asyncio
    return asyncio.run(run_reg38_compliance_check(
        model=model,
        corporate_debtor_name=corporate_debtor_name,
        resolution_applicant_name=resolution_applicant_name,
        information_memorandum_text=information_memorandum_text,
        resolution_plan_text=resolution_plan_text,
        insolvency_type=insolvency_type,
        liquidation_value=liquidation_value,
        extra_context=extra_context,
        system_skills=system_skills,
    ))


# Export
__all__ = [
    "run_reg38_compliance_check",
    "run_reg38_compliance_check_sync",
    "Reg38ComplianceOutput",
]
