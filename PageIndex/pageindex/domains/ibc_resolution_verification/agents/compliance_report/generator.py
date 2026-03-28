"""
generator.py — Resolution Plan Verification Report Generator
=============================================================
Generates a professional compliance report from verification results.

Usage:
    report = generate_verification_report(matter_id)
    html_output = generate_html_report(matter_id)
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional
from string import Template

import db
from pageindex.domains.ibc_resolution_verification.agents.insolvency_verifier.schema import (
    ResolutionPlanVerificationReport,
    ComplianceObjection,
)

log = logging.getLogger(__name__)


def _format_currency(amount: float) -> str:
    """Format amount as Indian Rupees."""
    if amount is None:
        return "N/A"
    if amount >= 10000000:  # 1 Crore
        return f"₹{amount/10000000:.2f} Cr"
    elif amount >= 100000:  # 1 Lakh
        return f"₹{amount/100000:.2f} Lakh"
    else:
        return f"₹{amount:,.2f}"


def _format_status(score: int, threshold: int = 75) -> str:
    """Format status based on score."""
    if score >= threshold:
        return "✓ COMPLIANT"
    elif score >= 50:
        return "⚠ PARTIALLY COMPLIANT"
    else:
        return "✗ NON-COMPLIANT"


def _build_criterion_checks_table(section_29a: dict) -> str:
    """Build markdown table for Section 29A checks."""
    checks = section_29a.get("individual_checks", [])
    if not checks:
        return "*No eligibility checks recorded*"

    lines = ["| Criterion | Status | Evidence | Confidence |", "|-----------|--------|----------|------------|"]

    for check in checks:
        criterion = check.get("criterion_code", "N/A")
        status = "✗ VIOLATED" if check.get("is_violated") else "✓ CLEAR"
        evidence = check.get("evidence", "N/A")[:50] + "..." if check.get("evidence") else "N/A"
        confidence = check.get("confidence", "N/A")

        lines.append(f"| {criterion} | {status} | {evidence} | {confidence} |")

    return "\n".join(lines)


def _build_mandatory_contents_table(reg38: dict) -> str:
    """Build markdown table for Regulation 38 mandatory contents."""
    contents = reg38.get("mandatory_contents", [])
    if not contents:
        return "*No compliance checks recorded*"

    lines = ["| Requirement | Status | Reference | Score |", "|-------------|--------|-----------|-------|"]

    for content in contents:
        code = content.get("requirement_code", "N/A")
        name = content.get("requirement_name", "N/A")
        present = "✓ Present" if content.get("is_present") else "✗ Missing"
        ref = content.get("plan_reference", "N/A") or "N/A"
        score = content.get("compliance_score", 0)

        lines.append(f"| {code}: {name} | {present} | {ref} | {score}/10 |")

    return "\n".join(lines)


def _build_creditor_class_analysis_table(financial: dict) -> str:
    """Build markdown table for creditor class analysis."""
    analysis = financial.get("creditor_class_analysis", [])
    if not analysis:
        return "*No creditor analysis recorded*"

    lines = ["| Class | Admitted | Plan Payout | Haircut | vs Liquidation |", "|-------|----------|-------------|---------|----------------|"]

    for cls in analysis:
        class_name = cls.get("creditor_class", "N/A").replace("_", " ").title()
        admitted = _format_currency(cls.get("admitted_claims", 0))
        payout = _format_currency(cls.get("proposed_payment", 0))
        haircut = f"{cls.get('haircut', 0):.1f}%"
        vs_liq = "✓ Better" if cls.get("is_better_than_liquidation") else "✗ Worse"

        lines.append(f"| {class_name} | {admitted} | {payout} | {haircut} | {vs_liq} |")

    return "\n".join(lines)


def _build_objections_list(objections: list, level: str = "critical") -> str:
    """Build markdown list of objections."""
    if not objections:
        return f"*No {level} objections identified*"

    lines = []
    for i, obj in enumerate(objections, 1):
        title = obj.get("title", "N/A")
        description = obj.get("description", "N/A")
        regulation = obj.get("regulation_reference", "N/A")
        suggested_fix = obj.get("suggested_fix", "")

        lines.append(f"{i}. **{title}** ({regulation})")
        lines.append(f"   - {description}")
        if suggested_fix:
            lines.append(f"   - *Suggested Fix*: {suggested_fix}")
        lines.append("")

    return "\n".join(lines)


def _build_sensitivity_table(financial: dict) -> str:
    """Build sensitivity analysis table."""
    sensitivity = financial.get("sensitivity_analysis", {})
    if not sensitivity:
        return "*No sensitivity analysis recorded*"

    lines = ["| Scenario | Viable | Notes |", "|----------|--------|-------|"]

    for name, data in sensitivity.items():
        viable = "✓ Yes" if data.get("viable") else "✗ No"
        notes = data.get("notes", "N/A")
        lines.append(f"| {name.replace('_', ' ').title()} | {viable} | {notes} |")

    return "\n".join(lines)


def _build_risks_table(financial: dict) -> str:
    """Build implementation risks table."""
    risks = financial.get("implementation_risks", [])
    if not risks:
        return "*No risks identified*"

    lines = ["| Category | Description | Likelihood | Impact | Severity |", "|----------|-------------|------------|--------|----------|"]

    for risk in risks:
        category = risk.get("category", "N/A").title()
        description = risk.get("description", "N/A")[:40] + "..."
        likelihood = risk.get("likelihood", "N/A").title()
        impact = risk.get("impact", "N/A").title()
        severity = risk.get("severity", "N/A").upper()

        lines.append(f"| {category} | {description} | {likelihood} | {impact} | {severity} |")

    return "\n".join(lines)


def generate_verification_report(matter_id: int, output_format: str = "markdown") -> str:
    """
    Generate a verification report for an insolvency matter.

    Args:
        matter_id: The matter ID
        output_format: "markdown" or "html"

    Returns:
        The formatted report as a string
    """
    log.info("Generating verification report | matter_id=%s | format=%s", matter_id, output_format)

    # Load matter data
    matter = db.get_insolvency_matter(matter_id)
    if not matter:
        raise ValueError(f"Matter {matter_id} not found")

    # Load JSON reports
    section_29a = json.loads(matter.get("section_29a_report") or "{}")
    reg38 = json.loads(matter.get("reg38_compliance_report") or "{}")
    financial = json.loads(matter.get("financial_assessment") or "{}")
    verification = json.loads(matter.get("verification_report") or "{}")

    # Load template
    template_path = Path(__file__).parent / "template.md"
    if template_path.exists():
        template_text = template_path.read_text()
    else:
        raise FileNotFoundError(f"Template not found: {template_path}")

    # Build context for template
    context = {
        # Report metadata
        "report_number": f"{matter_id:05d}",
        "year": datetime.now().year,
        "report_date": matter.get("updated_at", datetime.now().isoformat())[:10],
        "generated_at": datetime.now().isoformat(),

        # Corporate details
        "corporate_debtor_name": matter.get("corporate_debtor_name", "N/A"),
        "resolution_applicant_name": matter.get("resolution_applicant_name", "N/A"),
        "rp_name": matter.get("rp_name", "N/A"),
        "insolvency_type": matter.get("insolvency_type", "cirp").upper(),

        # Scores
        "overall_compliance_score": matter.get("overall_compliance_score", 0),
        "section_29a_score": section_29a.get("confidence_score", 0),
        "reg38_compliance_score": reg38.get("overall_compliance_score", 0),
        "financial_viability_score": financial.get("financial_viability_score", 0),

        # Status
        "section_29a_status": _format_status(section_29a.get("confidence_score", 0)),
        "reg38_status": _format_status(reg38.get("overall_compliance_score", 0)),
        "financial_status": _format_status(financial.get("financial_viability_score", 0)),

        # Section 29A
        "section_29a_eligible_text": "✓ ELIGIBLE" if section_29a.get("is_eligible") else "✗ INELIGIBLE",
        "criterion_checks_table": _build_criterion_checks_table(section_29a),
        "red_flags_list": "\n".join([f"- {flag}" for flag in section_29a.get("red_flags", [])]) or "*No red flags*",
        "section_29a_recommendation": section_29a.get("recommendation", "N/A"),

        # Regulation 38
        "mandatory_contents_table": _build_mandatory_contents_table(reg38),
        "has_management_change": "Yes" if reg38.get("has_management_change") else "No",
        "management_change_details": json.dumps(reg38.get("management_change", {}), indent=2) if reg38.get("management_change") else "*No management change details*",
        "oc_payment_status": reg38.get("operational_creditors_payment_status", "N/A").replace("_", " ").title(),
        "oc_payment_amount": reg38.get("payment_proposals", [{}])[0].get("proposed_payment", 0) if reg38.get("payment_proposals") else 0,
        "oc_payment_timeline": reg38.get("payment_proposals", [{}])[0].get("payment_timeline", "N/A") if reg38.get("payment_proposals") else "N/A",
        "fc_payment_status": reg38.get("financial_creditors_payment_status", "N/A").replace("_", " ").title(),
        "fc_payment_amount": sum(p.get("proposed_payment", 0) for p in reg38.get("payment_proposals", []) if "financial" in p.get("creditor_class", "")),
        "fc_liquidation_comparison": "Better than liquidation" if financial.get("plan_is_better") else "Worse than liquidation",
        "implementation_timeline": reg38.get("implementation_timeline", {}).get("total_duration_months", "N/A") if reg38.get("implementation_timeline") else "N/A",
        "timeline_details": json.dumps(reg38.get("implementation_timeline", {}), indent=2) if reg38.get("implementation_timeline") else "*No timeline details*",
        "critical_gaps_list": "\n".join([f"- {gap}" for gap in reg38.get("critical_gaps", [])]) or "*No critical gaps*",

        # Financial
        "plan_value": financial.get("total_plan_value", 0),
        "liquidation_value": financial.get("liquidation_value", 0),
        "plan_vs_liquidation_ratio": financial.get("plan_vs_liquidation_ratio", 0),
        "plan_is_better": "Yes" if financial.get("plan_is_better") else "No",
        "creditor_class_analysis_table": _build_creditor_class_analysis_table(financial),
        "total_admitted_claims": financial.get("total_admitted_claims", 0),
        "total_proposed_payout": financial.get("total_proposed_payout", 0),
        "overall_haircut_percentage": financial.get("overall_haircut_percentage", 0),

        # Financial Ratios
        "dscr": financial.get("financial_ratios", {}).get("dscr", 0) if financial.get("financial_ratios") else 0,
        "dscr_status": _format_status(int((financial.get("financial_ratios", {}).get("dscr", 0) / 1.2) * 100)) if financial.get("financial_ratios") else "N/A",
        "debt_equity": financial.get("financial_ratios", {}).get("debt_equity", 0) if financial.get("financial_ratios") else 0,
        "debt_equity_status": _format_status(int((2.0 / financial.get("financial_ratios", {}).get("debt_equity", 1)) * 100)) if financial.get("financial_ratios") and financial["financial_ratios"].get("debt_equity") else "N/A",
        "interest_coverage": financial.get("financial_ratios", {}).get("interest_coverage", 0) if financial.get("financial_ratios") else 0,
        "interest_coverage_status": _format_status(int((financial.get("financial_ratios", {}).get("interest_coverage", 0) / 2.0) * 100)) if financial.get("financial_ratios") else "N/A",
        "current_ratio": financial.get("financial_ratios", {}).get("current_ratio", 0) if financial.get("financial_ratios") else 0,
        "current_ratio_status": _format_status(int((financial.get("financial_ratios", {}).get("current_ratio", 0) / 1.0) * 100)) if financial.get("financial_ratios") else "N/A",

        # Sensitivity & Risks
        "sensitivity_analysis_table": _build_sensitivity_table(financial),
        "implementation_risks_table": _build_risks_table(financial),

        # Objections
        "critical_objections_list": _build_objections_list(verification.get("critical_objections", [])),
        "major_objections_list": _build_objections_list(verification.get("major_objections", []), "major"),
        "minor_objections_list": _build_objections_list(verification.get("minor_objections", []), "minor"),

        # Recommendations
        "suggested_modifications_list": "\n".join([f"{i+1}. {mod}" for i, mod in enumerate(verification.get("suggested_modifications", []))]) or "*No modifications suggested*",
        "recommendation": verification.get("recommendation", "N/A").upper().replace("_", " "),
        "recommendation_reasoning": verification.get("recommendation_reasoning", "N/A"),
        "next_steps": _get_next_steps(verification.get("recommendation", "")),

        # IP Attestation
        "ip_verification_status": matter.get("ip_verification_status", "pending").upper(),
        "ip_notes": matter.get("ip_notes", "N/A"),

        # Executive summary
        "executive_summary": _generate_executive_summary(matter, section_29a, reg38, financial, verification),

        # JSON Annexures
        "section_29a_report_json": json.dumps(section_29a, indent=2),
        "reg38_report_json": json.dumps(reg38, indent=2),
        "financial_assessment_json": json.dumps(financial, indent=2),
        "liquidation_waterfall_json": json.dumps(json.loads(matter.get("liquidation_waterfall") or "{}"), indent=2),
    }

    # Substitute values into template
    report = template_text.format(**context)

    if output_format == "html":
        report = _markdown_to_html(report)

    log.info("Verification report generated | matter_id=%s | length=%s chars", matter_id, len(report))

    return report


def _generate_executive_summary(matter: dict, section_29a: dict, reg38: dict,
                                 financial: dict, verification: dict) -> str:
    """Generate executive summary text."""
    cd_name = matter.get("corporate_debtor_name", "the Corporate Debtor")
    applicant = matter.get("resolution_applicant_name", "the Resolution Applicant")

    parts = [f"This report presents the verification findings for the resolution plan submitted by {applicant} for {cd_name}."]

    # Section 29A summary
    if section_29a.get("is_eligible"):
        parts.append(f"The applicant has been found ELIGIBLE under Section 29A with a confidence score of {section_29a.get('confidence_score', 0)}/100.")
    else:
        parts.append(f"**WARNING**: The applicant has been found INELIGIBLE under Section 29A. Disqualifications: {', '.join(section_29a.get('summary_disqualifications', []))}")

    # Reg 38 summary
    score = reg38.get("overall_compliance_score", 0)
    if score >= 75:
        parts.append(f"The plan demonstrates COMPLIANCE with Regulation 38 mandatory contents (Score: {score}/100).")
    elif score >= 50:
        parts.append(f"The plan demonstrates PARTIAL COMPLIANCE with Regulation 38 (Score: {score}/100). Critical gaps require attention.")
    else:
        parts.append(f"**WARNING**: The plan shows SIGNIFICANT GAPS in mandatory contents (Score: {score}/100).")

    # Financial summary
    if financial.get("plan_is_better"):
        ratio = financial.get("plan_vs_liquidation_ratio", 0)
        parts.append(f"Financially, the plan is VIABLE with a Plan/Liquidation ratio of {ratio:.2f}x.")
    else:
        parts.append(f"**WARNING**: The plan value is LESS than the liquidation value. Creditor approval will be required.")

    # Final recommendation
    rec = verification.get("recommendation", "")
    if rec == "approve":
        parts.append("Based on the comprehensive analysis, the plan is RECOMMENDED FOR APPROVAL.")
    elif rec == "approve_with_modifications":
        parts.append("The plan is RECOMMENDED FOR APPROVAL WITH MODIFICATIONS as detailed in Section 6.")
    else:
        parts.append("The plan is NOT RECOMMENDED FOR APPROVAL due to critical objections identified.")

    return " ".join(parts)


def _get_next_steps(recommendation: str) -> str:
    """Get next steps based on recommendation."""
    if recommendation == "approve":
        return """1. Present plan to CoC for voting
2. Obtain required majority approval (66%)
3. File plan with Adjudicating Authority
4. Obtain AA approval"""
    elif recommendation == "approve_with_modifications":
        return """1. Address suggested modifications
2. Re-verify modified plan
3. Present to CoC for voting
4. Obtain AA approval"""
    else:
        return """1. Review critical objections
2. Consider alternative applicants
3. Explore liquidation if no viable plans"""


def _markdown_to_html(markdown_text: str) -> str:
    """Convert markdown to HTML."""
    # Basic markdown to HTML conversion
    html = markdown_text

    # Convert headers
    for i in range(6, 0, -1):
        html = html.replace(f"{'#' * i} ", f"<h{i}>")
        html = html.replace(f"\n{'#' * i} ", f"\n<h{i}>")

    # Convert bold
    html = html.replace("**", "<strong>", 1)
    html = html.replace("**", "</strong>", 1)

    # Convert italic
    html = html.replace("*", "<em>", 1)
    html = html.replace("*", "</em>", 1)

    # Convert tables (basic)
    lines = html.split("\n")
    in_table = False
    html_lines = []

    for line in lines:
        if line.startswith("|"):
            if not in_table:
                html_lines.append("<table>")
                in_table = True
            cells = [c.strip() for c in line.split("|")[1:-1]]
            if "---" in line:
                continue
            html_lines.append("<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        else:
            if in_table:
                html_lines.append("</table>")
                in_table = False
            html_lines.append(line)

    if in_table:
        html_lines.append("</table>")

    return "\n".join(html_lines)


def save_report_to_file(matter_id: int, output_path: str, format: str = "markdown"):
    """
    Generate and save report to file.

    Args:
        matter_id: The matter ID
        output_path: Path to save the report
        format: "markdown" or "html"
    """
    report = generate_verification_report(matter_id, format)

    # Add extension if not present
    if format == "html" and not output_path.endswith(".html"):
        output_path += ".html"
    elif format == "markdown" and not output_path.endswith(".md"):
        output_path += ".md"

    Path(output_path).write_text(report)
    log.info("Report saved | matter_id=%s | path=%s", matter_id, output_path)


# Export
__all__ = [
    "generate_verification_report",
    "save_report_to_file",
    "_format_currency",
    "_format_status",
]
