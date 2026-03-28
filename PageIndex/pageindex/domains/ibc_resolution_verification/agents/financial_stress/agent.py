"""
financial_stress/agent.py — Financial Stress-Test Agent
=======================================================
Stress-tests resolution plans against liquidation waterfall
and assesses financial viability.

Usage:
    result = await run_financial_stress_test(
        model="anthropic/claude-sonnet-4-6",
        corporate_debtor_name="ABC Ltd",
        liquidation_waterfall=waterfall_dict,
        payment_proposals=payment_list,
        resolution_plan_text="...",
    )
"""

import instructor
from pydantic import BaseModel, Field
from typing import Literal, Optional, List, Dict
import logging
import litellm
from pathlib import Path
import json

log = logging.getLogger(__name__)

# Import schemas and calculator
from ..insolvency_verifier.schema import (
    FinancialViabilityAssessment,
    PaymentProposal,
    CreditorClass,
)
from pageindex.liquidation_calculator import LiquidationCalculator, CreditorClaim


class SensitivityScenario(BaseModel):
    """One sensitivity test scenario."""
    name: str = Field(description="e.g., 'Base Case', 'Downside'")
    assumptions: str
    is_viable: bool
    notes: str


class ImplementationRisk(BaseModel):
    """Risk assessment for implementation."""
    category: Literal["market", "operational", "regulatory", "financial", "legal", "other"]
    description: str
    likelihood: Literal["low", "medium", "high"]
    impact: Literal["low", "medium", "high"]
    severity: Literal["critical", "serious", "manageable"] = "manageable"


class CreditorClassAnalysis(BaseModel):
    """Analysis for one creditor class."""
    creditor_class: str
    admitted_claims: float
    proposed_payment: float
    payment_percentage: float = Field(ge=0, le=100)
    liquidation_value: float
    is_better_than_liquidation: bool
    difference: float
    haircut: float = Field(ge=0, le=100)


class FinancialRatios(BaseModel):
    """Key financial ratios."""
    dscr: Optional[float] = None  # Debt Service Coverage Ratio
    debt_equity: Optional[float] = None
    interest_coverage: Optional[float] = None
    current_ratio: Optional[float] = None


class FinancialStressOutput(BaseModel):
    """Structured output for financial stress-test."""

    corporate_debtor_name: str
    total_plan_value: float
    liquidation_value: float
    plan_vs_liquidation_ratio: float
    plan_is_better: bool

    creditor_class_analysis: List[CreditorClassAnalysis] = Field(default_factory=list)

    total_admitted_claims: float
    total_proposed_payout: float
    overall_haircut_percentage: float

    financial_ratios: Optional[FinancialRatios] = None

    sensitivity_analysis: List[SensitivityScenario] = Field(default_factory=list)

    implementation_risks: List[ImplementationRisk] = Field(default_factory=list)

    critical_findings: List[str] = Field(default_factory=list)
    red_flags: List[str] = Field(default_factory=list)
    feasibility_concerns: List[str] = Field(default_factory=list)

    implementation_feasible: bool = False
    has_sufficient_cash_flow: bool = False
    cash_flow_analysis: str = ""

    financial_viability_score: int = Field(ge=0, le=100)
    recommendation: Literal["financially_viable", "conditionally_viable", "not_viable"] = "conditionally_viable"


# Initialize instructor client
_instructor_client = instructor.from_litellm(litellm.completion)


async def run_financial_stress_test(
    model: str,
    corporate_debtor_name: str,
    liquidation_waterfall: Dict,
    payment_proposals: List[Dict],
    resolution_plan_text: str,
    implementation_timeline_months: Optional[int] = None,
    extra_context: Optional[dict] = None,
    system_skills: Optional[str] = None,
) -> FinancialViabilityAssessment:
    """
    Run financial stress-test on resolution plan.

    Args:
        model: LLM model to use
        corporate_debtor_name: Name of the corporate debtor
        liquidation_waterfall: Output from LiquidationCalculator
        payment_proposals: Payment proposals from Reg38 agent
        resolution_plan_text: Full text of resolution plan
        implementation_timeline_months: Timeline for implementation
        extra_context: Additional context
        system_skills: System prompt override

    Returns:
        FinancialViabilityAssessment with full analysis
    """

    # Load prompts
    skills_path = Path(__file__).parent / "skills.md"
    task_path = Path(__file__).parent / "task.md"

    if system_skills:
        skills = system_skills
    elif skills_path.exists():
        skills = skills_path.read_text()
    else:
        skills = "You are a financial viability specialist for IBC resolution plans."

    # Load task template
    if task_path.exists():
        task_template = task_path.read_text()
    else:
        task_template = """
Perform financial stress-test for the following resolution plan.

Corporate Debtor: {corporate_debtor_name}
Liquidation Value: ₹{liquidation_value}
Plan Value: ₹{plan_value}

Liquidation Waterfall:
{liquidation_waterfall_json}

Payment Proposals:
{payment_proposals_json}

Resolution Plan:
{resolution_plan_text}

Provide detailed financial analysis.
"""

    # Extract values from waterfall
    total_liquidation = liquidation_waterfall.get('total_distributed', 0)
    waterfall_steps = liquidation_waterfall.get('waterfall_steps', [])

    # Calculate plan total
    plan_total = sum(p.get('proposed_payment', 0) for p in payment_proposals)

    # Build class analysis
    class_mapping = {
        'workmen_24months': 'operational_creditors',  # Map to OC for simplicity
        'employees_other': 'operational_creditors',
        'financial_creditors': 'financial_creditors',
        'operational_creditors': 'operational_creditors',
        'government_dues': 'government_dues',
        'other_debts': 'other_debts',
    }

    # Create lookup for liquidation values
    liquidation_by_class = {}
    for step in waterfall_steps:
        class_code = step.get('class', '')
        liquidation_by_class[class_code] = step.get('amount_distributed', 0)

    # Build per-class analysis
    per_class_analysis = []
    for proposal in payment_proposals:
        creditor_class = proposal.get('creditor_class', '')
        admitted = proposal.get('admitted_claims', 0)
        plan_payout = proposal.get('proposed_payment', 0)

        # Map to liquidation class
        liquidation_class = class_mapping.get(creditor_class, creditor_class)
        liquidation_val = liquidation_by_class.get(liquidation_class, 0)

        if admitted > 0:
            pct = (plan_payout / admitted) * 100
            haircut = 100 - pct
        else:
            pct = 0
            haircut = 0

        per_class_analysis.append({
            'creditor_class': creditor_class,
            'admitted_claims': admitted,
            'proposed_payment': plan_payout,
            'payment_percentage': round(pct, 2),
            'liquidation_value': liquidation_val,
            'is_better_than_liquidation': plan_payout >= liquidation_val,
            'difference': round(plan_payout - liquidation_val, 2),
            'haircut': round(haircut, 2),
        })

    # Calculate total admitted
    total_admitted = sum(p.get('admitted_claims', 0) for p in payment_proposals)
    overall_haircut = ((total_admitted - plan_total) / total_admitted * 100) if total_admitted > 0 else 0

    # Format task
    max_doc_len = 20000
    rp_truncated = resolution_plan_text[:max_doc_len] + (
        "... [truncated]" if len(resolution_plan_text) > max_doc_len else ""
    )

    task = task_template.format(
        corporate_debtor_name=corporate_debtor_name,
        liquidation_value=total_liquidation,
        plan_value=plan_total,
        liquidation_waterfall_json=json.dumps(liquidation_waterfall, indent=2),
        payment_proposals_json=json.dumps(payment_proposals, indent=2),
        resolution_plan_text=rp_truncated,
        implementation_months=implementation_timeline_months or "Not specified",
    )

    log.info(
        "Running financial stress-test | cd=%s | plan=₹%s | liquidation=₹%s | model=%s",
        corporate_debtor_name, plan_total, total_liquidation, model
    )

    try:
        result = await _instructor_client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": skills},
                {"role": "user", "content": task},
            ],
            response_model=FinancialStressOutput,
            temperature=0,
            max_retries=2,
        )

        log.info(
            "Financial stress-test complete | score=%s | recommendation=%s | plan_better=%s",
            result.financial_viability_score,
            result.recommendation,
            result.plan_is_better
        )

        # Convert to standard assessment format
        assessment = FinancialViabilityAssessment(
            corporate_debtor_name=result.corporate_debtor_name,
            total_plan_value=result.total_plan_value,
            upfront_component=result.total_plan_value * 0.4,  # Estimate if not specified
            deferred_component=result.total_plan_value * 0.6,
            liquidation_value=result.liquidation_value,
            plan_vs_liquidation_ratio=result.plan_vs_liquidation_ratio,
            total_admitted_claims=result.total_admitted_claims,
            total_proposed_payout=result.total_proposed_payout,
            overall_haircut_percentage=result.overall_haircut_percentage,
            creditor_class_analysis=[
                PaymentProposal(
                    creditor_class=a.creditor_class,
                    proposed_payment=a.proposed_payment,
                    payment_percentage=a.payment_percentage,
                    is_paid_in_full=a.haircut == 0,
                    liquidation_value=a.liquidation_value,
                    is_better_than_liquidation=a.is_better_than_liquidation,
                )
                for a in result.creditor_class_analysis
            ],
            implementation_feasible=result.implementation_feasible,
            feasibility_concerns=result.feasibility_concerns,
            has_sufficient_cash_flow=result.has_sufficient_cash_flow,
            cash_flow_analysis=result.cash_flow_analysis,
        )

        return assessment

    except Exception as e:
        log.error("Financial stress-test failed: %s", str(e))
        return FinancialViabilityAssessment(
            corporate_debtor_name=corporate_debtor_name,
            total_plan_value=plan_total,
            liquidation_value=total_liquidation,
            plan_vs_liquidation_ratio=plan_total / total_liquidation if total_liquidation > 0 else 0,
            total_admitted_claims=total_admitted,
            total_proposed_payout=plan_total,
            overall_haircut_percentage=overall_haircut,
            creditor_class_analysis=[],
            implementation_feasible=False,
            feasibility_concerns=[f"Financial stress-test failed: {str(e)}"],
            has_sufficient_cash_flow=False,
            cash_flow_analysis="Assessment failed",
        )


def run_financial_stress_test_sync(
    model: str,
    corporate_debtor_name: str,
    liquidation_waterfall: Dict,
    payment_proposals: List[Dict],
    resolution_plan_text: str,
    implementation_timeline_months: Optional[int] = None,
    extra_context: Optional[dict] = None,
    system_skills: Optional[str] = None,
) -> FinancialViabilityAssessment:
    """Synchronous wrapper."""
    import asyncio
    return asyncio.run(run_financial_stress_test(
        model=model,
        corporate_debtor_name=corporate_debtor_name,
        liquidation_waterfall=liquidation_waterfall,
        payment_proposals=payment_proposals,
        resolution_plan_text=resolution_plan_text,
        implementation_timeline_months=implementation_timeline_months,
        extra_context=extra_context,
        system_skills=system_skills,
    ))


# Export
__all__ = [
    "run_financial_stress_test",
    "run_financial_stress_test_sync",
    "FinancialStressOutput",
    "CreditorClassAnalysis",
    "ImplementationRisk",
]
