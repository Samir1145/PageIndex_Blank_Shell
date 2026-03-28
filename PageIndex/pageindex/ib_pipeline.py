"""
ib_pipeline.py
~~~~~~~~~~~~~~
IBC Resolution Plan Verification Pipeline (5-Stage)
====================================================

Replaces the adversarial 7-agent pipeline with a streamlined
5-stage verification flow for Insolvency and Bankruptcy Code, 2016.

Flow:
  1. run_ib_stage_document_intake(matter_id)
       - Extract key information from IM and Resolution Plan
       - Parse creditor claims for waterfall
       - Status: pending → intake_running → intake_done

  2. run_ib_stage_eligibility(matter_id)
       - Section 29A eligibility check
       - Verify applicant is not disqualified
       - Status: intake_done → eligibility_running → eligibility_done

  3. run_ib_stage_compliance(matter_id)
       - Regulation 38 compliance check
       - Verify mandatory contents present
       - Status: eligibility_done → compliance_running → compliance_done

  4. run_ib_stage_financial_check(matter_id)
       - Calculate liquidation waterfall (Section 53(1))
       - Stress-test plan against liquidation
       - Verify Section 30(2)(a) and (b) compliance
       - Status: compliance_done → financial_running → financial_done

  5. run_ib_stage_final_report(matter_id)
       - Compile verification report
       - Generate final recommendation
       - Status: financial_done → complete

Each stage updates the insolvency_matters table status.
Exceptions update status to "error" with error_message.
"""

from __future__ import annotations

import json
import logging
from typing import Dict, List, Optional
from concurrent.futures import ThreadPoolExecutor

import db
from pageindex.utils import ConfigLoader
from pageindex.liquidation_calculator import LiquidationCalculator, CreditorClaim

# Import agents from IBC Resolution Verification domain
from pageindex.domains.ibc_resolution_verification.agents.eligibility_29a.agent import run_section_29a_check_sync
from pageindex.domains.ibc_resolution_verification.agents.reg38_compliance.agent import run_reg38_compliance_check_sync
from pageindex.domains.ibc_resolution_verification.agents.financial_stress.agent import run_financial_stress_test_sync
from pageindex.domains.ibc_resolution_verification.agents.insolvency_verifier.schema import (
    ResolutionPlanVerificationReport,
    ComplianceObjection,
)
from pageindex.domains.ibc_resolution_verification.agents.compliance_report.agent import generate_compliance_report
from pageindex.domains.ibc_resolution_verification.agents.intake.agent import run_intake_agent_sync
log = logging.getLogger(__name__)

# Load config for model selection
_config_loader = ConfigLoader()
_CONFIG = _config_loader.load()


def _get_model_for_stage(stage: str) -> str:
    """Get appropriate model for each pipeline stage."""
    # _CONFIG is SimpleNamespace, convert to dict for dict operations
    config_dict = vars(_CONFIG) if hasattr(_CONFIG, '__dict__') else _CONFIG if isinstance(_CONFIG, dict) else {}
    pipeline_config = config_dict.get("pipeline", {})

    stage_model_map = {
        "intake": pipeline_config.get("model_fast", "anthropic/claude-haiku-4-5"),
        "eligibility": pipeline_config.get("model_fast", "anthropic/claude-haiku-4-5"),
        "compliance": pipeline_config.get("model_balanced", "anthropic/claude-sonnet-4-6"),
        "financial": pipeline_config.get("model_powerful", "anthropic/claude-opus-4-6"),
        "report": pipeline_config.get("model_fast", "anthropic/claude-haiku-4-5"),
    }

    return stage_model_map.get(stage, "anthropic/claude-sonnet-4-6")


def _get_document_text(doc_id: int | None) -> str:
    """Load all page texts for a document from DB."""
    if doc_id is None:
        return ""
    with db.get_db() as conn:
        rows = conn.execute(
            "SELECT page_num, text FROM document_pages WHERE doc_id = ? ORDER BY page_num",
            (doc_id,),
        ).fetchall()
    if not rows:
        log.warning("No page text found for doc_id=%s", doc_id)
        return ""
    return "\n\n".join(f"[Page {r['page_num']}]\n{r['text']}" for r in rows)


def _get_matter_document_text(matter_id: int, doc_type: str) -> str:
    """Get document text by type for an insolvency matter."""
    with db.get_db() as conn:
        row = conn.execute(
            """SELECT d.id FROM matter_documents md
               JOIN documents d ON md.doc_id = d.id
               WHERE md.matter_id = ? AND md.document_type = ?""",
            (matter_id, doc_type),
        ).fetchone()

        if row:
            return _get_document_text(row["id"])
    return ""


# =============================================================================
# STAGE 1: Document Intake
# =============================================================================

def run_ib_stage_document_intake(matter_id: int):
    """
    Stage 1: Extract information from IM and Resolution Plan.

    - Parse Information Memorandum for CD details
    - Parse Resolution Plan for applicant details and payment proposals
    - Extract creditor claims for waterfall calculation
    - Run Intake Agent for structured extraction
    """
    log.info("IB Stage 1: Document Intake | matter_id=%s", matter_id)

    try:
        db.update_matter_status(matter_id, "intake_running")

        # Get matter details
        matter = db.get_insolvency_matter(matter_id)
        if not matter:
            raise ValueError(f"Matter {matter_id} not found")

        # Get document texts
        im_text = _get_matter_document_text(matter_id, "information_memorandum")
        rp_text = _get_matter_document_text(matter_id, "resolution_plan")

        if not im_text:
            log.warning("No Information Memorandum found for matter_id=%s", matter_id)
        if not rp_text:
            log.warning("No Resolution Plan found for matter_id=%s", matter_id)

        # Run Intake Agent for structured extraction
        model = _get_model_for_stage("intake")
        try:
            intake_result = run_intake_agent_sync(
                model=model,
                information_memorandum_text=im_text,
                resolution_plan_text=rp_text,
                corporate_debtor_name=matter.get("corporate_debtor_name", "Unknown"),
                resolution_applicant_name=matter.get("resolution_applicant_name", "Unknown"),
                insolvency_type=matter.get("insolvency_type", "cirp"),
            )
            # Store intake results
            intake_data = intake_result.model_dump_json()
            with db.get_db() as conn:
                conn.execute(
                    "UPDATE insolvency_results SET section_30_report = ? WHERE matter_id = ?",
                    (intake_data, matter_id)
                )
        except Exception as intake_err:
            log.warning("Intake agent failed (non-fatal) | matter_id=%s | %s", matter_id, str(intake_err))
            intake_data = None

        # Store extraction results (lightweight extraction, can be enhanced)
        extraction = {
            "corporate_debtor_name": matter.get("corporate_debtor_name"),
            "has_information_memorandum": bool(im_text),
            "has_resolution_plan": bool(rp_text),
            "im_length": len(im_text),
            "rp_length": len(rp_text),
        }

        # Get creditor claims from DB
        claims = db.get_creditor_claims(matter_id)

        if not claims:
            log.warning("No creditor claims found for matter_id=%s", matter_id)

        log.info(
            "Document intake complete | matter_id=%s | IM=%s chars | RP=%s chars | Claims=%d",
            matter_id, len(im_text), len(rp_text), len(claims)
        )

        db.update_matter_status(matter_id, "intake_done")

    except Exception as e:
        log.error("Document intake failed | matter_id=%s | %s", matter_id, str(e))
        db.update_matter_status(matter_id, "error", str(e))
        raise


# =============================================================================
# STAGE 2: Section 29A Eligibility
# =============================================================================

def run_ib_stage_eligibility(matter_id: int):
    """
    Stage 2: Section 29A Eligibility Check.

    Verifies that the resolution applicant is not disqualified
    under Section 29A of IBC 2016.
    """
    log.info("IB Stage 2: Eligibility Check | matter_id=%s", matter_id)

    try:
        db.update_matter_status(matter_id, "eligibility_running")

        # Get matter and documents
        matter = db.get_insolvency_matter(matter_id)
        if not matter:
            raise ValueError(f"Matter {matter_id} not found")

        im_text = _get_matter_document_text(matter_id, "information_memorandum")
        rp_text = _get_matter_document_text(matter_id, "resolution_plan")

        model = _get_model_for_stage("eligibility")

        # Run Section 29A eligibility check
        result = run_section_29a_check_sync(
            model=model,
            corporate_debtor_name=matter["corporate_debtor_name"],
            applicant_name=matter.get("resolution_applicant_name", "Unknown"),
            applicant_type="corporate",  # Can be inferred from documents
            information_memorandum_text=im_text,
            resolution_plan_text=rp_text,
            insolvency_type=matter.get("insolvency_type", "cirp"),
        )

        # Save results
        db.save_section_29a_report(
            matter_id=matter_id,
            report_json=result.model_dump_json(),
            is_eligible=result.is_eligible,
            score=result.confidence_score,
        )

        log.info(
            "Eligibility check complete | matter_id=%s | eligible=%s | score=%s",
            matter_id, result.is_eligible, result.confidence_score
        )

        db.update_matter_status(matter_id, "eligibility_done")

    except Exception as e:
        log.error("Eligibility check failed | matter_id=%s | %s", matter_id, str(e))
        db.update_matter_status(matter_id, "error", str(e))
        raise


# =============================================================================
# STAGE 3: Regulation 38 Compliance
# =============================================================================

def run_ib_stage_compliance(matter_id: int):
    """
    Stage 3: Regulation 38 Compliance Check.

    Verifies that the resolution plan contains all mandatory contents
    as required by Regulation 38 of IBBI Regulations.
    """
    log.info("IB Stage 3: Compliance Check | matter_id=%s", matter_id)

    try:
        db.update_matter_status(matter_id, "compliance_running")

        # Get matter and documents
        matter = db.get_insolvency_matter(matter_id)
        if not matter:
            raise ValueError(f"Matter {matter_id} not found")

        im_text = _get_matter_document_text(matter_id, "information_memorandum")
        rp_text = _get_matter_document_text(matter_id, "resolution_plan")

        model = _get_model_for_stage("compliance")

        # Run Regulation 38 compliance check
        result = run_reg38_compliance_check_sync(
            model=model,
            corporate_debtor_name=matter["corporate_debtor_name"],
            resolution_applicant_name=matter.get("resolution_applicant_name", "Unknown"),
            information_memorandum_text=im_text,
            resolution_plan_text=rp_text,
            insolvency_type=matter.get("insolvency_type", "cirp"),
        )

        # Save results
        db.save_reg38_compliance_report(
            matter_id=matter_id,
            report_json=result.model_dump_json(),
            score=result.overall_compliance_score,
        )

        log.info(
            "Compliance check complete | matter_id=%s | score=%s | gaps=%d",
            matter_id, result.overall_compliance_score, len(result.critical_gaps)
        )

        db.update_matter_status(matter_id, "compliance_done")

    except Exception as e:
        log.error("Compliance check failed | matter_id=%s | %s", matter_id, str(e))
        db.update_matter_status(matter_id, "error", str(e))
        raise


# =============================================================================
# STAGE 4: Financial Stress-Test
# =============================================================================

def run_ib_stage_financial_check(matter_id: int):
    """
    Stage 4: Financial Stress-Test.

    - Calculate liquidation waterfall per Section 53(1)
    - Compare plan payouts to liquidation values
    - Verify Section 30(2)(a) and (b) compliance
    - Assess financial feasibility
    """
    log.info("IB Stage 4: Financial Check | matter_id=%s", matter_id)

    try:
        db.update_matter_status(matter_id, "financial_running")

        # Get matter and documents
        matter = db.get_insolvency_matter(matter_id)
        if not matter:
            raise ValueError(f"Matter {matter_id} not found")

        rp_text = _get_matter_document_text(matter_id, "resolution_plan")

        # Get creditor claims and build waterfall
        db_claims = db.get_creditor_claims(matter_id)

        # Get liquidation value from matter or calculate
        liquidation_value = matter.get("liquidation_value")

        if not liquidation_value and db_claims:
            # Calculate from claims (use admitted amounts or claim amounts)
            total_realization = sum(
                c.get("admitted_amount") or c.get("claim_amount", 0)
                for c in db_claims
            )
            # Estimate liquidation realization (typically 30-50% of total claims)
            liquidation_value = total_realization * 0.4

        liquidation_value = liquidation_value or 0

        # Build waterfall
        calc = LiquidationCalculator(total_realization=liquidation_value)

        for claim in db_claims:
            calc.add_claim(CreditorClaim(
                creditor_name=claim["creditor_name"],
                creditor_class=claim["creditor_class"],
                claim_amount=claim["claim_amount"],
                admitted_amount=claim.get("admitted_amount"),
                is_secured=bool(claim.get("is_secured")),
            ))

        waterfall = calc.calculate()

        # Save waterfall
        db.save_liquidation_waterfall(matter_id, json.dumps(waterfall))

        # Get payment proposals from compliance report
        matter_full = db.get_insolvency_matter(matter_id)
        reg38_report_json = matter_full.get("reg38_compliance_report", "{}")

        try:
            reg38_report = json.loads(reg38_report_json)
            payment_proposals = reg38_report.get("payment_proposals", [])
        except:
            payment_proposals = []

        # If no payment proposals extracted, build from claims
        if not payment_proposals and db_claims:
            payment_proposals = [
                {
                    "creditor_class": c["creditor_class"],
                    "admitted_claims": c.get("admitted_amount") or c["claim_amount"],
                    "proposed_payment": c.get("admitted_amount") or c["claim_amount"],  # Assume full payment
                }
                for c in db_claims
            ]

        model = _get_model_for_stage("financial")

        # Run financial stress-test
        result = run_financial_stress_test_sync(
            model=model,
            corporate_debtor_name=matter["corporate_debtor_name"],
            liquidation_waterfall=waterfall,
            payment_proposals=payment_proposals,
            resolution_plan_text=rp_text,
        )

        # Save results
        db.save_financial_assessment(
            matter_id=matter_id,
            assessment_json=result.model_dump_json(),
            score=int(result.plan_vs_liquidation_ratio * 50) if result.plan_vs_liquidation_ratio else 50,
        )

        # Update liquidation and plan values
        with db.get_db() as conn:
            conn.execute(
                """UPDATE insolvency_matters
                   SET liquidation_value = ?, plan_value = ?
                   WHERE id = ?""",
                (liquidation_value, result.total_plan_value, matter_id)
            )

        log.info(
            "Financial check complete | matter_id=%s | plan=₹%s | liquidation=₹%s | ratio=%s",
            matter_id, result.total_plan_value, liquidation_value,
            result.plan_vs_liquidation_ratio
        )

        db.update_matter_status(matter_id, "financial_done")

    except Exception as e:
        log.error("Financial check failed | matter_id=%s | %s", matter_id, str(e))
        db.update_matter_status(matter_id, "error", str(e))
        raise


# =============================================================================
# STAGE 5: Final Verification Report
# =============================================================================

def run_ib_stage_final_report(matter_id: int):
    """
    Stage 5: Compile Final Verification Report.

    Combines outputs from all stages into a comprehensive
    verification report with final recommendation.
    """
    log.info("IB Stage 5: Final Report | matter_id=%s", matter_id)

    try:
        # Get complete matter data
        matter = db.get_insolvency_matter(matter_id)
        if not matter:
            raise ValueError(f"Matter {matter_id} not found")

        # Get all results
        section_29a_json = matter.get("section_29a_report", "{}")
        reg38_json = matter.get("reg38_compliance_report", "{}")
        financial_json = matter.get("financial_assessment", "{}")
        waterfall_json = matter.get("liquidation_waterfall", "{}")

        # Parse results
        try:
            section_29a = json.loads(section_29a_json) if section_29a_json else {}
        except:
            section_29a = {}

        try:
            reg38 = json.loads(reg38_json) if reg38_json else {}
        except:
            reg38 = {}

        try:
            financial = json.loads(financial_json) if financial_json else {}
        except:
            financial = {}

        try:
            waterfall = json.loads(waterfall_json) if waterfall_json else {}
        except:
            waterfall = {}

        # Calculate overall scores
        s29a_score = section_29a.get("confidence_score", 0)
        s29a_eligible = section_29a.get("is_eligible", False)

        reg38_score = reg38.get("overall_compliance_score", 0)
        reg38_compliant = reg38.get("recommendation") == "compliant"

        financial_score = int(financial.get("plan_vs_liquidation_ratio", 0) * 50)
        plan_is_better = financial.get("plan_is_better", False)

        # Calculate overall compliance score
        overall_score = int((s29a_score + reg38_score + financial_score) / 3)

        # Determine recommendation
        critical_objections = []
        major_objections = []

        # Check Section 29A
        if not s29a_eligible:
            critical_objections.append(ComplianceObjection(
                regulation_reference="Section 29A",
                severity="critical",
                title="Applicant Ineligible Under Section 29A",
                description=section_29a.get("summary_disqualifications", ["Unknown disqualification"])[0] if section_29a.get("summary_disqualifications") else "Applicant does not meet eligibility criteria",
                can_be_waived=False,
            ))

        # Check Reg 38 gaps
        for gap in reg38.get("critical_gaps", []):
            major_objections.append(ComplianceObjection(
                regulation_reference="Regulation 38",
                severity="major",
                title="Missing Mandatory Content",
                description=gap,
                can_be_waived=False,
            ))

        # Check financial viability
        if not plan_is_better:
            critical_objections.append(ComplianceObjection(
                regulation_reference="Section 30(2)(a)",
                severity="critical",
                title="Plan Value Less Than Liquidation Value",
                description=f"Plan value (₹{financial.get('total_plan_value', 0)}) is less than liquidation value (₹{financial.get('liquidation_value', 0)})",
                suggested_fix="Increase payouts to creditors or seek voting approval",
                can_be_waived=True,  # Can be approved by 66% CoC
            ))

        # Determine recommendation
        if critical_objections:
            recommendation = "reject"
            reasoning = "Critical objections identified that prevent approval. See objections list."
        elif major_objections:
            recommendation = "approve_with_modifications"
            reasoning = "Plan requires modifications to address major compliance gaps before approval."
        else:
            recommendation = "approve"
            reasoning = "Plan meets all eligibility, compliance, and financial viability requirements."

        # Build final report
        report = ResolutionPlanVerificationReport(
            corporate_debtor_name=matter["corporate_debtor_name"],
            resolution_applicant_name=matter.get("resolution_applicant_name", "Unknown"),
            insolvency_type=matter.get("insolvency_type", "cirp"),
            rp_name=matter.get("rp_name"),
            report_date=matter.get("updated_at", ""),
            is_section_29a_compliant=s29a_eligible,
            is_reg38_compliant=reg38_compliant,
            is_section_30_compliant=plan_is_better,
            is_financially_viable=plan_is_better,
            section_29a_score=s29a_score,
            reg38_compliance_score=reg38_score,
            section_30_compliance_score=financial_score,
            financial_viability_score=financial_score,
            overall_compliance_score=overall_score,
            critical_objections=critical_objections,
            major_objections=major_objections,
            minor_objections=[],
            observations=[],
            recommendation=recommendation,
            recommendation_reasoning=reasoning,
            suggested_modifications=[obj.suggested_fix for obj in major_objections if obj.suggested_fix],
        )

        # Save final report
        db.save_verification_report(
            matter_id=matter_id,
            report_json=report.model_dump_json(),
            overall_score=overall_score,
            recommendation=recommendation,
            reasoning=reasoning,
        )

        # Generate formatted compliance report (markdown)
        try:
            formatted_report = generate_compliance_report(matter_id, format="markdown")
            # Save formatted report to a separate column or file
            with db.get_db() as conn:
                conn.execute(
                    """UPDATE insolvency_results
                       SET formatted_report = ?,
                       updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
                       WHERE matter_id = ?""",
                    (formatted_report, matter_id)
                )
            log.info("Formatted compliance report generated | matter_id=%s", matter_id)
        except Exception as report_err:
            log.warning("Failed to generate formatted report | matter_id=%s | %s", matter_id, str(report_err))

        # Update matter status
        db.update_matter_status(matter_id, "complete")

        log.info(
            "Final report complete | matter_id=%s | score=%s | recommendation=%s | critical=%d | major=%d",
            matter_id, overall_score, recommendation, len(critical_objections), len(major_objections)
        )

    except Exception as e:
        log.error("Final report failed | matter_id=%s | %s", matter_id, str(e))
        db.update_matter_status(matter_id, "error", str(e))
        raise


# =============================================================================
# Pipeline Runner (All Stages)
# =============================================================================

def run_ib_pipeline_full(matter_id: int):
    """
    Run complete IBC verification pipeline (all 5 stages).

    This runs sequentially. For production use, stages should be
    triggered individually via API endpoints.
    """
    log.info("Starting full IBC pipeline | matter_id=%s", matter_id)

    run_ib_stage_document_intake(matter_id)
    run_ib_stage_eligibility(matter_id)
    run_ib_stage_compliance(matter_id)
    run_ib_stage_financial_check(matter_id)
    run_ib_stage_final_report(matter_id)

    log.info("Full IBC pipeline complete | matter_id=%s", matter_id)


# =============================================================================
# Helper: Create Matter with Documents
# =============================================================================

def create_ib_matter_with_documents(
    corporate_debtor_name: str,
    resolution_applicant_name: str,
    rp_name: str,
    insolvency_type: str = "cirp",
    im_doc_id: Optional[int] = None,
    rp_doc_id: Optional[int] = None,
    creditor_claims: Optional[List[Dict]] = None,
) -> int:
    """
    Create a new insolvency matter and attach documents.

    Args:
        corporate_debtor_name: Name of corporate debtor
        resolution_applicant_name: Name of resolution applicant
        rp_name: Resolution Professional name
        insolvency_type: "cirp" or "pre_pack"
        im_doc_id: Document ID for Information Memorandum
        rp_doc_id: Document ID for Resolution Plan
        creditor_claims: List of creditor claim dicts

    Returns:
        matter_id: ID of created matter
    """
    # Create matter
    matter_id = db.create_insolvency_matter(
        corporate_debtor_name=corporate_debtor_name,
        resolution_applicant_name=resolution_applicant_name,
        rp_name=rp_name,
        insolvency_type=insolvency_type,
    )

    # Attach documents
    if im_doc_id:
        db.attach_matter_document(matter_id, im_doc_id, "information_memorandum")

    if rp_doc_id:
        db.attach_matter_document(matter_id, rp_doc_id, "resolution_plan")

    # Add creditor claims
    if creditor_claims:
        for claim in creditor_claims:
            db.add_creditor_claim(
                matter_id=matter_id,
                creditor_name=claim["creditor_name"],
                creditor_class=claim["creditor_class"],
                claim_amount=claim["claim_amount"],
                admitted_amount=claim.get("admitted_amount"),
                is_secured=claim.get("is_secured", False),
            )

    log.info(
        "Created IB matter | id=%s | cd=%s | claims=%d",
        matter_id, corporate_debtor_name, len(creditor_claims or [])
    )

    return matter_id


# Export
__all__ = [
    # Stage runners
    "run_ib_stage_document_intake",
    "run_ib_stage_eligibility",
    "run_ib_stage_compliance",
    "run_ib_stage_financial_check",
    "run_ib_stage_final_report",
    "run_ib_pipeline_full",
    # Helpers
    "create_ib_matter_with_documents",
]
