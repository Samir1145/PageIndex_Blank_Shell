"""
compliance_report/agent.py — Compliance Report Generator
========================================================
Generates formatted verification reports from pipeline results.

Usage:
    report = generate_compliance_report(matter_id)
    html_report = generate_html_report(matter_id)
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Literal
from string import Template

import db

log = logging.getLogger(__name__)


def _format_currency(amount: float) -> str:
    """Format amount as Indian currency."""
    if amount >= 10000000:  # 1 Crore
        return f"₹{amount/10000000:.2f} Cr"
    elif amount >= 100000:  # 1 Lakh
        return f"₹{amount/100000:.2f} L"
    else:
        return f"₹{amount:,.2f}"


def _get_status_badge(status: bool) -> str:
    """Get status text with emoji."""
    return "✅ COMPLIANT" if status else "❌ NON-COMPLIANT"


def _generate_criterion_checks_table(checks: List[Dict]) -> str:
    """Generate markdown table for Section 29A checks."""
    if not checks:
        return "_No checks recorded_"

    rows = []
    rows.append("| Criterion | Status | Evidence | Confidence |")
    rows.append("|-----------|--------|----------|------------|")

    for check in checks:
        status = "🚫 Violated" if check.get("is_violated") else "✓ Clear"
        rows.append(
            f"| {check.get('criterion_code', 'N/A')} | {status} | "
            f"{check.get('evidence', 'N/A')[:50]}... | {check.get('confidence', 'N/A')} |"
        )

    return "\n".join(rows)


def _generate_mandatory_contents_table(contents: List[Dict]) -> str:
    """Generate markdown table for Reg 38 contents."""
    if not contents:
        return "_No contents recorded_"

    rows = []
    rows.append("| Requirement | Present | Reference | Score | Notes |")
    rows.append("|-------------|---------|-----------|-------|-------|")

    for content in contents:
        present = "✓" if content.get("is_present") else "✗"
        rows.append(
            f"| {content.get('requirement_code', 'N/A')} | {present} | "
            f"{content.get('plan_reference', 'N/A')} | "
            f"{content.get('compliance_score', 0)}/10 | {content.get('notes', '')[:30]} |"
        )

    return "\n".join(rows)


def _generate_creditor_analysis_table(analysis: List[Dict]) -> str:
    """Generate markdown table for creditor class analysis."""
    if not analysis:
        return "_No creditor analysis recorded_"

    rows = []
    rows.append("| Creditor Class | Admitted Claims | Plan Payout | Haircut | vs Liquidation |")
    rows.append("|----------------|-----------------|-------------|---------|----------------|")

    for item in analysis:
        vs_liq = "✓ Better" if item.get("is_better_than_liquidation") else "⚠️ Worse"
        rows.append(
            f"| {item.get('creditor_class', 'N/A')} | "
            f"{_format_currency(item.get('admitted_claims', 0))} | "
            f"{_format_currency(item.get('proposed_payment', 0))} | "
            f"{item.get('haircut', 0):.1f}% | {vs_liq} |"
        )

    return "\n".join(rows)


def _generate_objections_list(objections: List[Dict], level: str) -> str:
    """Generate formatted list of objections."""
    if not objections:
        return f"_No {level} objections identified_"

    items = []
    for i, obj in enumerate(objections, 1):
        waived = " (Can be waived with consent)" if obj.get("can_be_waived") else ""
        items.append(
            f"**{i}. [{obj.get('regulation_reference', 'N/A')}]** "
            f"{obj.get('title', 'N/A')}{waived}\n\n"
            f"   {obj.get('description', 'N/A')}\n\n"
            f"   *Suggested fix: {obj.get('suggested_fix', 'N/A')}*\n"
        )

    return "\n".join(items)


def generate_compliance_report(matter_id: int, format: Literal["markdown", "html", "json"] = "markdown") -> str:
    """
    Generate a compliance verification report for an insolvency matter.

    Args:
        matter_id: ID of the insolvency matter
        format: Output format (markdown, html, or json)

    Returns:
        Formatted report string
    """
    log.info("Generating compliance report | matter_id=%s | format=%s", matter_id, format)

    # Get matter data
    matter = db.get_insolvency_matter(matter_id)
    if not matter:
        raise ValueError(f"Matter {matter_id} not found")

    # Extract data from matter
    corporate_debtor_name = matter.get("corporate_debtor_name", "Unknown")
    resolution_applicant_name = matter.get("resolution_applicant_name", "Unknown")
    rp_name = matter.get("rp_name", "Not Specified")
    insolvency_type = matter.get("insolvency_type", "cirp").upper()
    report_date = matter.get("updated_at", datetime.now().isoformat())
    overall_score = matter.get("overall_compliance_score", 0)

    # Parse JSON reports
    try:
        section_29a = json.loads(matter.get("section_29a_report", "{}"))
    except:
        section_29a = {}

    try:
        reg38 = json.loads(matter.get("reg38_compliance_report", "{}"))
    except:
        reg38 = {}

    try:
        financial = json.loads(matter.get("financial_assessment", "{}"))
    except:
        financial = {}

    try:
        waterfall = json.loads(matter.get("liquidation_waterfall", "{}"))
    except:
        waterfall = {}

    # Load template
    template_path = Path(__file__).parent / "template.md"
    if template_path.exists():
        template_content = template_path.read_text()
    else:
        # Fallback simple template
        template_content = "# Verification Report\n\nCD: $corporate_debtor_name\n\nScore: $overall_compliance_score"

    # Prepare template data
    template_data = {
        # Report metadata
        "report_number": f"{matter_id:05d}",
        "year": datetime.now().year,
        "report_date": report_date,
        "insolvency_type": insolvency_type,
        "generated_at": datetime.now().isoformat(),

        # Basic info
        "corporate_debtor_name": corporate_debtor_name,
        "resolution_applicant_name": resolution_applicant_name,
        "rp_name": rp_name,
        "overall_compliance_score": overall_score,
        "recommendation": matter.get("recommendation", "PENDING").upper(),

        # Executive summary
        "executive_summary": _generate_executive_summary(matter, section_29a, reg38, financial),

        # Section 29A
        "section_29a_status": _get_status_badge(section_29a.get("is_eligible", False)),
        "section_29a_score": section_29a.get("confidence_score", 0),
        "section_29a_eligible_text": "ELIGIBLE" if section_29a.get("is_eligible") else "INELIGIBLE",
        "criterion_checks_table": _generate_criterion_checks_table(section_29a.get("individual_checks", [])),
        "red_flags_list": _generate_list(section_29a.get("red_flags", [])),
        "section_29a_recommendation": section_29a.get("recommendation", "Review required"),

        # Regulation 38
        "reg38_status": _get_status_badge(reg38.get("recommendation") == "compliant"),
        "reg38_compliance_score": reg38.get("overall_compliance_score", 0),
        "mandatory_contents_table": _generate_mandatory_contents_table(reg38.get("mandatory_contents", [])),
        "has_management_change": "Yes" if reg38.get("has_management_change") else "No",
        "management_change_details": json.dumps(reg38.get("management_change", {}), indent=2),
        "oc_payment_status": reg38.get("operational_creditors_payment_status", "Not specified"),
        "oc_payment_amount": _get_oc_payment(reg38),
        "oc_payment_timeline": "Within 1 year" if reg38.get("operational_creditors_payment_status") == "full" else "As per plan",
        "fc_payment_status": reg38.get("financial_creditors_payment_status", "Not specified"),
        "fc_payment_amount": _get_fc_payment(reg38),
        "fc_liquidation_comparison": "Better than liquidation" if financial.get("plan_is_better") else "Less than liquidation",
        "implementation_timeline": reg38.get("implementation_timeline", {}).get("total_duration_months", "Not specified"),
        "timeline_details": json.dumps(reg38.get("implementation_timeline", {}), indent=2),
        "critical_gaps_list": _generate_list(reg38.get("critical_gaps", [])),

        # Financial assessment
        "plan_value": financial.get("total_plan_value", 0),
        "liquidation_value": financial.get("liquidation_value", 0),
        "plan_vs_liquidation_ratio": financial.get("plan_vs_liquidation_ratio", 0),
        "plan_is_better": "Yes" if financial.get("plan_is_better") else "No",
        "creditor_class_analysis_table": _generate_creditor_analysis_table(financial.get("creditor_class_analysis", [])),
        "total_admitted_claims": financial.get("total_admitted_claims", 0),
        "total_proposed_payout": financial.get("total_proposed_payout", 0),
        "overall_haircut_percentage": financial.get("overall_haircut_percentage", 0),

        # Financial ratios
        "dscr": financial.get("financial_ratios", {}).get("dscr", 0) or 0,
        "dscr_status": "✓ Pass" if (financial.get("financial_ratios", {}).get("dscr") or 0) > 1.2 else "⚠️ Low",
        "debt_equity": financial.get("financial_ratios", {}).get("debt_equity", 0) or 0,
        "debt_equity_status": "✓ Pass" if (financial.get("financial_ratios", {}).get("debt_equity") or 99) < 2.0 else "⚠️ High",
        "interest_coverage": financial.get("financial_ratios", {}).get("interest_coverage", 0) or 0,
        "interest_coverage_status": "✓ Pass" if (financial.get("financial_ratios", {}).get("interest_coverage") or 0) > 2.0 else "⚠️ Low",
        "current_ratio": financial.get("financial_ratios", {}).get("current_ratio", 0) or 0,
        "current_ratio_status": "✓ Pass" if (financial.get("financial_ratios", {}).get("current_ratio") or 0) > 1.0 else "⚠️ Low",

        # Sensitivity analysis
        "sensitivity_analysis_table": _generate_sensitivity_table(financial.get("sensitivity_analysis", [])),

        # Implementation risks
        "implementation_risks_table": _generate_risks_table(financial.get("implementation_risks", [])),

        # Objections
        "critical_objections_list": _generate_objections_list(matter.get("critical_objections", []), "critical"),
        "major_objections_list": _generate_objections_list(matter.get("major_objections", []), "major"),
        "minor_objections_list": _generate_objections_list(matter.get("minor_objections", []), "minor"),

        # Suggested modifications
        "suggested_modifications_list": _generate_list(matter.get("suggested_modifications", [])),

        # Recommendation
        "recommendation_reasoning": matter.get("recommendation_reasoning", "No reasoning provided"),
        "next_steps": _generate_next_steps(matter.get("recommendation", "pending")),

        # IP attestation
        "ip_verification_status": matter.get("ip_verification_status", "pending").upper(),
        "ip_notes": matter.get("ip_notes", "No notes"),

        # Annexures (JSON dumps)
        "section_29a_report_json": json.dumps(section_29a, indent=2),
        "reg38_report_json": json.dumps(reg38, indent=2),
        "financial_assessment_json": json.dumps(financial, indent=2),
        "liquidation_waterfall_json": json.dumps(waterfall, indent=2),
    }

    # Fill template
    if format == "json":
        return json.dumps({
            "matter_id": matter_id,
            "corporate_debtor_name": corporate_debtor_name,
            "resolution_applicant_name": resolution_applicant_name,
            "overall_compliance_score": overall_score,
            "recommendation": matter.get("recommendation", "pending"),
            "section_29a": section_29a,
            "reg38_compliance": reg38,
            "financial_assessment": financial,
            "liquidation_waterfall": waterfall,
        }, indent=2)

    # For markdown/html, use string template substitution
    report = Template(template_content).safe_substitute(template_data)

    if format == "html":
        # Convert markdown to simple HTML
        report = _markdown_to_html(report)

    return report


def _generate_executive_summary(matter: Dict, s29a: Dict, reg38: Dict, financial: Dict) -> str:
    """Generate executive summary text."""
    parts = []

    # Eligibility
    if s29a.get("is_eligible"):
        parts.append("The resolution applicant is ELIGIBLE under Section 29A of IBC 2016.")
    else:
        parts.append("⚠️ The resolution applicant is INELIGIBLE under Section 29A and cannot submit a resolution plan.")

    # Compliance
    reg38_score = reg38.get("overall_compliance_score", 0)
    if reg38_score >= 75:
        parts.append(f"The resolution plan demonstrates GOOD COMPLIANCE with Regulation 38 (Score: {reg38_score}/100).")
    elif reg38_score >= 50:
        parts.append(f"The resolution plan shows PARTIAL COMPLIANCE with Regulation 38 (Score: {reg38_score}/100) and requires modifications.")
    else:
        parts.append(f"⚠️ The resolution plan shows POOR COMPLIANCE with Regulation 38 (Score: {reg38_score}/100).")

    # Financial
    if financial.get("plan_is_better"):
        ratio = financial.get("plan_vs_liquidation_ratio", 0)
        parts.append(f"The plan is FINANCIALLY VIABLE, offering {ratio:.2f}x the liquidation value.")
    else:
        parts.append("⚠️ The plan offers LESS VALUE than liquidation and requires CoC approval with 66% majority.")

    return " ".join(parts)


def _generate_list(items: List[str]) -> str:
    """Generate markdown list."""
    if not items:
        return "_None identified_"
    return "\n".join(f"- {item}" for item in items)


def _generate_sensitivity_table(scenarios: List) -> str:
    """Generate sensitivity analysis table."""
    if not scenarios:
        return "_No sensitivity analysis recorded_"

    rows = ["| Scenario | Viable | Notes |", "|----------|--------|-------|"]
    for scenario in scenarios:
        viable = "✓ Yes" if scenario.get("is_viable") else "✗ No"
        rows.append(f"| {scenario.get('name', 'N/A')} | {viable} | {scenario.get('notes', 'N/A')[:40]} |")
    return "\n".join(rows)


def _generate_risks_table(risks: List) -> str:
    """Generate risks table."""
    if not risks:
        return "_No significant risks identified_"

    rows = ["| Category | Risk | Likelihood | Impact | Severity |", "|----------|------|------------|--------|----------|"]
    for risk in risks:
        rows.append(
            f"| {risk.get('category', 'N/A')} | {risk.get('description', 'N/A')[:30]} | "
            f"{risk.get('likelihood', 'N/A')} | {risk.get('impact', 'N/A')} | {risk.get('severity', 'N/A')} |"
        )
    return "\n".join(rows)


def _get_oc_payment(reg38: Dict) -> float:
    """Extract OC payment from reg38 report."""
    for proposal in reg38.get("payment_proposals", []):
        if proposal.get("creditor_class") == "operational_creditors":
            return proposal.get("proposed_payment", 0)
    return 0


def _get_fc_payment(reg38: Dict) -> float:
    """Extract FC payment from reg38 report."""
    for proposal in reg38.get("payment_proposals", []):
        if proposal.get("creditor_class") == "financial_creditors":
            return proposal.get("proposed_payment", 0)
    return 0


def _generate_next_steps(recommendation: str) -> str:
    """Generate next steps based on recommendation."""
    steps = {
        "approve": [
            "1. Present plan to CoC for voting",
            "2. Obtain requisite majority approval (66% by value)",
            "3. File plan with NCLT for approval",
            "4. Implement plan as per timeline"
        ],
        "approve_with_modifications": [
            "1. Address suggested modifications",
            "2. Re-run verification on modified plan",
            "3. If satisfactory, present to CoC",
            "4. Obtain NCLT approval"
        ],
        "reject": [
            "1. Notify applicant of rejection reasons",
            "2. Request revised plan (if applicable)",
            "3. Consider liquidation if no viable plan received"
        ],
        "pending": [
            "1. Complete verification process",
            "2. Review all objections",
            "3. Make final recommendation"
        ]
    }
    return "\n".join(steps.get(recommendation, steps["pending"]))


def _markdown_to_html(markdown_text: str) -> str:
    """Simple markdown to HTML conversion."""
    html = markdown_text

    # Headers
    html = html.replace("# ", "<h1>").replace("\n## ", "</h1>\n<h2>")
    html = html.replace("## ", "<h2>").replace("\n### ", "</h2>\n<h3>")
    html = html.replace("### ", "<h3>")

    # Bold and italic
    html = html.replace("**", "<strong>", 1).replace("**", "</strong>", 1)

    # Lists
    html = html.replace("\n- ", "</li>\n<li>")

    # Add basic HTML structure
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Resolution Plan Verification Report</title>
        <style>
            body {{ font-family: Arial, sans-serif; margin: 40px; line-height: 1.6; }}
            h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; padding-bottom: 10px; }}
            h2 {{ color: #34495e; margin-top: 30px; }}
            table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
            th, td {{ border: 1px solid #ddd; padding: 12px; text-align: left; }}
            th {{ background-color: #3498db; color: white; }}
            tr:nth-child(even) {{ background-color: #f2f2f2; }}
            .compliant {{ color: green; }}
            .non-compliant {{ color: red; }}
        </style>
    </head>
    <body>
        {html}
    </body>
    </html>
    """

    return html


# Export
__all__ = [
    "generate_compliance_report",
]
