"""
pipeline.py
~~~~~~~~~~~
Orchestrates the 4-Agent Adversarial Multi-Agent Synthesis Pipeline.

Flow:
  1. run_pipeline_analyst(case_id)
       Reads case documents from DB, runs Analyst Agent on each (in parallel threads).
       The Analyst combines extraction + self-audit in one LLM pass per party.
       Status: analyst_running → analyst_done

  2. run_pipeline_registrar(case_id)
       Reads analyst outputs, runs Registrar Agent (frames issues + procedural analysis).
       Status: registrar_running → registrar_done

  3. run_pipeline_devils_advocate(case_id)
       Stress-tests procedurally cleared issues (proceed=True).
       Status: devils_advocate_running → review_pending
       *** Human review gate: must call approve_matrix() before step 4 ***

  4. run_pipeline_judge(case_id)
       Single-call Judge: all IRAC decisions + final order in one pass.
       Status: judge_running → judge_done → complete (Drafter is now a template renderer)

Each stage is called from a background thread in server.py.
Exceptions update the case status to "error".

Legacy stages (run_pipeline_clerk, run_pipeline_verifier, run_pipeline_procedural,
run_pipeline_drafter) are retained for backward compatibility with existing cases.
"""

from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

import db
from pageindex.agents import (
    run_analyst,
    run_citation_auditor,
    run_clerk,
    run_devils_advocate,
    run_drafter,
    run_judge,
    run_judge_final_order,
    run_judge_on_issue,
    run_registrar,
    run_timeline_extractor,
    run_verifier,
)
# Import schemas from domain-based locations
from pageindex.domains.legal_adjudication.agents.registrar.schema import AdversarialMatrix, FramedIssue  # noqa: F401
from pageindex.domains.legal_adjudication.agents.judge.schema import DraftCourtOrder, ReasonedDecision
from pageindex.domains.legal_adjudication.agents.analyst.schema import AnalystOutput
from pageindex.domains.legal_adjudication.agents.clerk.schema import StandardizedPartySubmission
from pageindex.domains.legal_adjudication.agents.verifier.schema import VerifiedPartySubmission
from pageindex.domains.legal_adjudication.agents.citation_auditor.schema import CitationAuditReport

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_document_text(doc_id: int | None) -> str:
    """Load all page texts for a document from DB and concatenate."""
    if doc_id is None:
        return ""
    with db.get_db() as conn:
        rows = conn.execute(
            "SELECT page_num, text FROM document_pages WHERE doc_id = ? ORDER BY page_num",
            (doc_id,),
        ).fetchall()
    if not rows:
        log.warning("No page text found in DB for doc_id=%s", doc_id)
        return ""
    return "\n\n".join(f"[Page {r['page_num']}]\n{r['text']}" for r in rows)


def _format_citation_audit_summary(audit_json: str | None) -> str:
    """Render a CitationAuditReport as a concise text summary for the Judge prompt."""
    if not audit_json:
        return ""
    try:
        report = CitationAuditReport.model_validate_json(audit_json)
    except Exception:
        return ""

    if not report.results:
        return ""

    lines = [
        f"Total citations checked: {report.total_case_citations} | "
        f"Found: {report.total_found} | Not found: {report.total_not_found} | "
        f"Misrepresented: {report.total_misrepresented} | "
        f"Unverified: {report.total_unverified}",
        "",
    ]
    for r in report.results:
        if not r.is_case_citation:
            continue
        if not r.found:
            status = "NOT FOUND"
        elif r.claimed_holding_matches is False:
            status = "MISREPRESENTED"
        elif r.verification_method == "unverified":
            status = "UNVERIFIED"
        else:
            status = "VERIFIED"

        line = f"- [{status}] {r.citation} (relied on by {r.party_role})"
        if r.case_title:
            line += f" — {r.case_title}"
        lines.append(line)
        if r.discrepancy_note:
            lines.append(f"  Discrepancy: {r.discrepancy_note}")

    return "\n".join(lines)


def _format_tree_for_analyst(doc_id: int | None) -> str:
    """
    Render the PageIndex tree as enriched, section-marked text for the Analyst Agent.
    Falls back to plain page text if no tree nodes exist.
    """
    if doc_id is None:
        return ""

    with db.get_db() as conn:
        nodes = conn.execute(
            """SELECT node_id, title, summary, start_page, end_page, level
               FROM tree_nodes
               WHERE doc_id = ?
               ORDER BY start_page, level""",
            (doc_id,),
        ).fetchall()

        pages = conn.execute(
            "SELECT page_num, text FROM document_pages WHERE doc_id = ? ORDER BY page_num",
            (doc_id,),
        ).fetchall()

    if not nodes:
        if not pages:
            log.warning("No page text found in DB for doc_id=%s", doc_id)
            return ""
        return "\n\n".join(f"[Page {r['page_num']}]\n{r['text']}" for r in pages)

    page_text: dict[int, str] = {r["page_num"]: r["text"] for r in pages}

    sections: list[str] = []
    for node in nodes:
        nid        = node["node_id"] or "?"
        title      = node["title"]  or "(untitled)"
        summary    = node["summary"] or ""
        start_page = node["start_page"] or 0
        end_page   = node["end_page"]   or start_page
        indent     = "  " * (node["level"] or 0)

        page_range = f"p.{start_page}" if start_page == end_page else f"p.{start_page}-{end_page}"
        header = f"{indent}[§ {nid} | {page_range} | {title}]"

        block_parts = [header]
        if summary:
            block_parts.append(f"{indent}Summary: {summary}")

        for pnum in range(start_page, end_page + 1):
            txt = page_text.get(pnum, "").strip()
            if txt:
                block_parts.append(f"{indent}[Page {pnum}]\n{txt}")

        sections.append("\n".join(block_parts))

    return "\n\n".join(sections)


def _merge_analyst_outputs(docs: list[dict]) -> dict[str, AnalystOutput]:
    """
    Group analyst outputs by party_role and merge multi-doc parties.
    """
    by_role: dict[str, list[AnalystOutput]] = {}
    for cd in docs:
        if not cd.get("analyst_output"):
            continue
        out = AnalystOutput.model_validate_json(cd["analyst_output"])
        by_role.setdefault(cd["party_role"], []).append(out)

    merged: dict[str, AnalystOutput] = {}
    for role, outputs in by_role.items():
        if len(outputs) == 1:
            merged[role] = outputs[0]
            continue
        seen_issues: set[str] = set()
        seen_prayers: set[str] = set()
        merged[role] = AnalystOutput(
            party_role=outputs[0].party_role,
            document_type=outputs[0].document_type,
            extracted_facts=[f for o in outputs for f in o.extracted_facts],
            issues_raised=[
                i for o in outputs for i in o.issues_raised
                if not (i in seen_issues or seen_issues.add(i))
            ],
            cited_laws_and_cases=[c for o in outputs for c in o.cited_laws_and_cases],
            prayers=[
                p for o in outputs for p in o.prayers
                if not (p in seen_prayers or seen_prayers.add(p))
            ],
            overall_confidence=sum(o.overall_confidence for o in outputs) / len(outputs),
            flags=[f for o in outputs for f in (o.flags or [])],
            citation_audit=[c for o in outputs for c in (o.citation_audit or [])],
            internal_contradictions=[c for o in outputs for c in (o.internal_contradictions or [])],
        )
    return merged


def _merge_clerk_outputs(docs: list[dict]) -> dict[str, StandardizedPartySubmission]:
    """Legacy helper: group clerk outputs by party_role and merge."""
    by_role: dict[str, list[StandardizedPartySubmission]] = {}
    for cd in docs:
        if not cd.get("clerk_output"):
            continue
        sub = StandardizedPartySubmission.model_validate_json(cd["clerk_output"])
        by_role.setdefault(cd["party_role"], []).append(sub)

    merged: dict[str, StandardizedPartySubmission] = {}
    for role, subs in by_role.items():
        if len(subs) == 1:
            merged[role] = subs[0]
            continue
        seen_issues: set[str] = set()
        seen_prayers: set[str] = set()
        merged[role] = StandardizedPartySubmission(
            party_role=subs[0].party_role,
            document_type=subs[0].document_type,
            extracted_facts=[f for s in subs for f in s.extracted_facts],
            issues_raised=[
                i for s in subs for i in s.issues_raised
                if not (i in seen_issues or seen_issues.add(i))
            ],
            cited_laws_and_cases=[c for s in subs for c in s.cited_laws_and_cases],
            prayers=[
                p for s in subs for p in s.prayers
                if not (p in seen_prayers or seen_prayers.add(p))
            ],
        )
    return merged


def _merge_verifier_outputs(docs: list[dict]) -> dict[str, VerifiedPartySubmission]:
    """Legacy helper: group verifier outputs by party_role and merge."""
    by_role: dict[str, list[VerifiedPartySubmission]] = {}
    for cd in docs:
        if not cd.get("verifier_output"):
            continue
        audit = VerifiedPartySubmission.model_validate_json(cd["verifier_output"])
        by_role.setdefault(cd["party_role"], []).append(audit)

    merged: dict[str, VerifiedPartySubmission] = {}
    for role, audits in by_role.items():
        if len(audits) == 1:
            merged[role] = audits[0]
            continue
        merged[role] = VerifiedPartySubmission(
            party_role=audits[0].party_role,
            overall_confidence=sum(a.overall_confidence for a in audits) / len(audits),
            flags=[f for a in audits for f in (a.flags or [])],
            citation_audit=[c for a in audits for c in (a.citation_audit or [])],
            internal_contradictions=[
                c for a in audits for c in (a.internal_contradictions or [])
            ],
        )
    return merged


# ---------------------------------------------------------------------------
# Stage 1 — Analyst  (replaces Clerk + Verifier)
# ---------------------------------------------------------------------------

def run_pipeline_analyst(case_id: int):
    """
    Run Analyst Agent on every case document in parallel.
    Each call extracts AND self-audits in one LLM pass, replacing the
    previous two-pass Clerk + Verifier chain.
    Status: analyst_running → analyst_done
    """
    log.info("Pipeline ANALYST START | case_id=%s", case_id)
    db.update_case_status(case_id, "analyst_running")

    case = db.get_case(case_id)
    model = case["model"]
    case_docs = db.get_case_documents(case_id)

    if not case_docs:
        db.update_case_status(case_id, "error", "No documents attached to this case.")
        raise ValueError(f"Case {case_id} has no documents.")

    errors = []

    def _run_analyst_for_doc(cd: dict):
        # ── Load pre-extracted analysis (Mode A path) ──────────────────────
        analysis_row = None
        plaint_data  = None
        try:
            analysis_row = db.get_document_analysis(cd["doc_id"])
            if analysis_row and analysis_row.get("plaint_json"):
                plaint_data = json.loads(analysis_row["plaint_json"])
        except Exception:
            analysis_row = None
            plaint_data  = None

        has_analysis = bool(
            analysis_row
            and (
                analysis_row.get("facts_json")
                or analysis_row.get("citations_json")
                or analysis_row.get("issues_json")
                or analysis_row.get("prayers_json")
            )
        )

        mode = "A (pre-extracted)" if has_analysis else "B (raw text fallback)"
        log.info(
            "Analyst using %s | case_doc_id=%s | doc_id=%s",
            mode, cd["id"], cd["doc_id"],
        )

        db.set_analyst_status(cd["id"], "running")
        try:
            if has_analysis:
                output = run_analyst(
                    model=model,
                    party_role=cd["party_role"],
                    document_type=cd["document_type"],
                    plaint_data=plaint_data,
                    pre_extracted_data=analysis_row,
                )
            else:
                doc_text = _format_tree_for_analyst(cd["doc_id"])
                output = run_analyst(
                    model=model,
                    party_role=cd["party_role"],
                    document_type=cd["document_type"],
                    document_text=doc_text,
                    plaint_data=plaint_data,
                )
            db.save_analyst_output(cd["id"], output.model_dump_json())
        except Exception as exc:
            db.set_analyst_status(cd["id"], "error")
            log.error("Analyst error | case_doc_id=%s | %s", cd["id"], exc)
            return cd["id"], str(exc)

        return cd["id"], None

    with ThreadPoolExecutor(max_workers=min(len(case_docs), 4)) as pool:
        futures = {pool.submit(_run_analyst_for_doc, cd): cd for cd in case_docs}
        for fut in as_completed(futures):
            _, err = fut.result()
            if err:
                errors.append(err)

    if errors:
        db.update_case_status(case_id, "error", "; ".join(errors))
        raise RuntimeError(f"Analyst stage failed for case {case_id}: {errors}")

    # ── Citation Auditor (non-fatal sub-step) ──────────────────────────────
    try:
        fresh_docs = db.get_case_documents(case_id)
        analyst_outputs = _merge_analyst_outputs(fresh_docs)
        if analyst_outputs:
            # Convert AnalystOutput to StandardizedPartySubmission for citation auditor
            clerk_like: dict[str, StandardizedPartySubmission] = {}
            for role, ao in analyst_outputs.items():
                clerk_like[role] = StandardizedPartySubmission(
                    party_role=ao.party_role,
                    document_type=ao.document_type,
                    extracted_facts=ao.extracted_facts,  # type: ignore[arg-type]
                    issues_raised=ao.issues_raised,
                    cited_laws_and_cases=ao.cited_laws_and_cases,  # type: ignore[arg-type]
                    prayers=ao.prayers,
                )
            audit = run_citation_auditor(model=model, submissions=clerk_like)
            db.save_citation_audit(case_id, audit.model_dump_json())
            log.info(
                "Pipeline CITATION AUDIT DONE | case_id=%s | checked=%d | found=%d | "
                "not_found=%d | misrepresented=%d",
                case_id,
                audit.total_case_citations,
                audit.total_found,
                audit.total_not_found,
                audit.total_misrepresented,
            )
    except Exception as exc:
        log.warning(
            "Citation Auditor failed (non-fatal) | case_id=%s | %s",
            case_id, exc,
        )

    db.update_case_status(case_id, "analyst_done")
    log.info("Pipeline ANALYST DONE | case_id=%s | docs=%d", case_id, len(case_docs))


# ---------------------------------------------------------------------------
# Stage 2 — Registrar  (absorbs Procedural)
# ---------------------------------------------------------------------------

def run_pipeline_registrar(case_id: int):
    """
    Build AdversarialMatrix from analyst outputs.
    Now includes per-issue procedural analysis in the same call.
    Status: registrar_running → registrar_done
    """
    log.info("Pipeline REGISTRAR START | case_id=%s", case_id)
    db.update_case_status(case_id, "registrar_running")

    case = db.get_case(case_id)
    model = case["model"]
    case_docs = db.get_case_documents(case_id)

    # Try new analyst outputs first; fall back to legacy clerk outputs
    analyst_outputs = _merge_analyst_outputs(case_docs)

    if analyst_outputs.get("Petitioner") and analyst_outputs.get("Respondent"):
        petitioner = analyst_outputs["Petitioner"]
        respondent = analyst_outputs["Respondent"]
        log.info("Registrar using analyst outputs | case_id=%s", case_id)
    else:
        # Legacy fallback: use clerk outputs (for old cases run before analyst stage existed)
        for cd in case_docs:
            if not cd["clerk_output"]:
                db.update_case_status(case_id, "error", f"Missing clerk/analyst output for case_doc {cd['id']}")
                raise ValueError(f"clerk/analyst output missing for case_doc_id={cd['id']}")

        clerk_outputs = _merge_clerk_outputs(case_docs)
        petitioner = clerk_outputs.get("Petitioner")
        respondent = clerk_outputs.get("Respondent")
        log.info("Registrar using legacy clerk outputs | case_id=%s", case_id)

    if not petitioner or not respondent:
        missing = [r for r in ("Petitioner", "Respondent")
                   if not analyst_outputs.get(r) and not _merge_clerk_outputs(case_docs).get(r)]
        db.update_case_status(case_id, "error", f"Missing submissions for: {missing}")
        raise ValueError(f"Missing outputs for roles: {missing}")

    # Inject any prior rejection reason
    prior_result = db.get_case_result(case_id)
    rejection_feedback = prior_result.get("rejection_reason") if prior_result else None

    matrix = run_registrar(
        model=model,
        petitioner_analyst=petitioner,
        respondent_analyst=respondent,
        rejection_feedback=rejection_feedback,
    )
    db.save_adversarial_matrix(case_id, matrix.model_dump_json())

    # ── Timeline Extractor (non-fatal sub-step) ────────────────────────────
    try:
        # Build submission-like objects for timeline extractor
        if isinstance(petitioner, AnalystOutput):
            pet_sub = StandardizedPartySubmission(
                party_role=petitioner.party_role,
                document_type=petitioner.document_type,
                extracted_facts=petitioner.extracted_facts,  # type: ignore[arg-type]
                issues_raised=petitioner.issues_raised,
                cited_laws_and_cases=petitioner.cited_laws_and_cases,  # type: ignore[arg-type]
                prayers=petitioner.prayers,
            )
            res_sub = StandardizedPartySubmission(
                party_role=respondent.party_role,
                document_type=respondent.document_type,
                extracted_facts=respondent.extracted_facts,  # type: ignore[arg-type]
                issues_raised=respondent.issues_raised,
                cited_laws_and_cases=respondent.cited_laws_and_cases,  # type: ignore[arg-type]
                prayers=respondent.prayers,
            )
        else:
            pet_sub = petitioner
            res_sub = respondent

        timeline = run_timeline_extractor(
            model=model,
            case_title=case["title"],
            petitioner_submission=pet_sub,
            respondent_submission=res_sub,
            undisputed_background=matrix.undisputed_background,
        )
        db.save_case_timeline(case_id, timeline.model_dump_json())
        log.info("Timeline Extractor done | case_id=%s | events=%d", case_id, len(timeline.events))
    except Exception as exc:
        log.warning("Timeline Extractor failed (non-fatal) | case_id=%s | %s", case_id, exc)

    db.update_case_status(case_id, "registrar_done")
    log.info(
        "Pipeline REGISTRAR DONE | case_id=%s | issues=%d | issues_barred=%d",
        case_id,
        len(matrix.framed_issues),
        sum(1 for i in matrix.framed_issues if not i.proceed),
    )


# ---------------------------------------------------------------------------
# Stage 3 — Devil's Advocate  (unchanged)
# ---------------------------------------------------------------------------

def run_pipeline_devils_advocate(case_id: int):
    """
    Stress-test procedurally cleared issues (proceed=True) before human review.
    Reads adversarial_matrix directly (no separate sifted_matrix needed).
    Status: devils_advocate_running → review_pending
    """
    log.info("Pipeline DEVIL'S ADVOCATE START | case_id=%s", case_id)

    result = db.get_case_result(case_id)
    if not result or not result.get("adversarial_matrix"):
        db.update_case_status(case_id, "error", "No adversarial matrix found.")
        raise ValueError(f"Case {case_id}: adversarial_matrix not found in case_results.")

    db.update_case_status(case_id, "devils_advocate_running")

    case = db.get_case(case_id)
    model = case["model"]
    case_title = case["title"]

    matrix = AdversarialMatrix.model_validate_json(result["adversarial_matrix"])

    # Filter to only procedurally cleared issues
    issues_to_adjudicate = [i for i in matrix.framed_issues if i.proceed]
    if not issues_to_adjudicate:
        log.warning("No cleared issues after procedural sifting — falling back to all issues | case_id=%s", case_id)
        issues_to_adjudicate = matrix.framed_issues

    stress = run_devils_advocate(
        model=model,
        case_title=case_title,
        issues_to_adjudicate=issues_to_adjudicate,
    )

    # Store in stress_tested_matrix for backward compatibility with frontend
    stress_data = {
        "sifted_matrix": {
            "adversarial_matrix": matrix.model_dump(),
            "procedural_analysis": {
                "issues_to_proceed": [i.issue_id for i in issues_to_adjudicate],
                "issues_flagged": [i.issue_id for i in matrix.framed_issues if not i.proceed],
            },
        },
        "stress_tested_matrix": stress.model_dump(),
    }
    db.save_stress_tested_matrix(case_id, json.dumps(stress_data))
    db.update_case_status(case_id, "review_pending")
    log.info(
        "Pipeline DEVIL'S ADVOCATE DONE | case_id=%s | stress_tests=%d",
        case_id,
        len(stress.stress_tests),
    )


# ---------------------------------------------------------------------------
# Stage 4 — Judge  (single-call, all issues + final order)
# ---------------------------------------------------------------------------

def run_pipeline_judge(case_id: int):
    """
    Run Judge Agent in a single call: all IRAC decisions + final order.
    No separate Drafter call needed — result is stored and pipeline completes.
    Status: judge_running → judge_done → complete
    """
    log.info("Pipeline JUDGE START | case_id=%s", case_id)

    result = db.get_case_result(case_id)
    if not result or result["human_review_status"] != "approved":
        raise PermissionError(f"Case {case_id}: AdversarialMatrix not approved by human reviewer.")

    db.update_case_status(case_id, "judge_running")

    case = db.get_case(case_id)
    model = case["model"]
    case_title = case["title"]

    matrix = AdversarialMatrix.model_validate_json(result["adversarial_matrix"])
    background_facts = "\n".join(f"- {f}" for f in matrix.undisputed_background)

    # Use procedural flags embedded in FramedIssue (new pipeline) or
    # fall back to sifted_matrix for old cases
    issues_to_decide = [i for i in matrix.framed_issues if i.proceed]
    if not issues_to_decide:
        # Either all issues are cleared (no procedural bar set) or legacy case
        if result.get("sifted_matrix"):
            try:
                sifted_data = json.loads(result["sifted_matrix"])
                proc = sifted_data.get("procedural_analysis", {})
                ids_to_proceed = set(proc.get("issues_to_proceed", []))
                if ids_to_proceed:
                    issues_to_decide = [
                        i for i in matrix.framed_issues
                        if i.issue_id in ids_to_proceed
                    ]
                    log.info(
                        "Judge using legacy sifted_matrix | %d issues | case_id=%s",
                        len(issues_to_decide), case_id,
                    )
            except Exception:
                pass
    if not issues_to_decide:
        issues_to_decide = matrix.framed_issues   # final fallback — all issues

    log.info("Judge adjudicating %d issues | case_id=%s", len(issues_to_decide), case_id)

    citation_audit_summary = _format_citation_audit_summary(result.get("citation_audit"))

    # ── Single-call Judge ──────────────────────────────────────────────────
    court_order = run_judge(
        model=model,
        case_title=case_title,
        background_facts=background_facts,
        issues=issues_to_decide,
        citation_audit_summary=citation_audit_summary,
    )

    db.save_draft_court_order(case_id, court_order.model_dump_json())
    db.update_case_status(case_id, "judge_done")
    log.info(
        "Pipeline JUDGE DONE | case_id=%s | issues_decided=%d",
        case_id, len(court_order.reasoned_decisions),
    )

    # ── Template Drafter (no LLM call) ────────────────────────────────────
    try:
        db.update_case_status(case_id, "drafter_running")
        formal_order = run_drafter(
            model=model,
            case_title=case_title,
            forum=case_title,
            jurisdiction_style="indian_high_court",
            draft_order=court_order,
        )
        db.save_formal_court_order(case_id, formal_order.model_dump_json())
        log.info("Pipeline DRAFTER (template) DONE | case_id=%s", case_id)
    except Exception as exc:
        log.warning("Drafter template failed (non-fatal) | case_id=%s | %s", case_id, exc)

    db.update_case_status(case_id, "complete")
    log.info("Pipeline COMPLETE | case_id=%s", case_id)
    return court_order


# ---------------------------------------------------------------------------
# Legacy stage runners — retained for old cases / backward compatibility
# ---------------------------------------------------------------------------

def run_pipeline_clerk(case_id: int):
    """
    LEGACY: Run Clerk+Verifier chain. New cases should use run_pipeline_analyst().
    Retained for backward compatibility with existing cases that haven't been re-run.
    """
    log.info("Pipeline CLERK (LEGACY) START | case_id=%s", case_id)
    db.update_case_status(case_id, "clerk_running")

    case = db.get_case(case_id)
    model = case["model"]
    case_docs = db.get_case_documents(case_id)

    if not case_docs:
        db.update_case_status(case_id, "error", "No documents attached to this case.")
        raise ValueError(f"Case {case_id} has no documents.")

    errors = []

    def _clerk_then_verify(cd: dict):
        analysis_row = None
        plaint_data  = None
        try:
            analysis_row = db.get_document_analysis(cd["doc_id"])
            if analysis_row and analysis_row.get("plaint_json"):
                plaint_data = json.loads(analysis_row["plaint_json"])
        except Exception:
            analysis_row = None
            plaint_data  = None

        has_analysis = bool(
            analysis_row
            and (
                analysis_row.get("facts_json")
                or analysis_row.get("citations_json")
                or analysis_row.get("issues_json")
                or analysis_row.get("prayers_json")
            )
        )

        db.set_clerk_status(cd["id"], "running")
        try:
            if has_analysis:
                submission = run_clerk(
                    model=model,
                    party_role=cd["party_role"],
                    document_type=cd["document_type"],
                    plaint_data=plaint_data,
                    pre_extracted_data=analysis_row,
                )
            else:
                clerk_text = _format_tree_for_analyst(cd["doc_id"])
                submission = run_clerk(
                    model=model,
                    party_role=cd["party_role"],
                    document_type=cd["document_type"],
                    document_text=clerk_text,
                    plaint_data=plaint_data,
                )
            db.save_clerk_output(cd["id"], submission.model_dump_json())
        except Exception as exc:
            db.set_clerk_status(cd["id"], "error")
            log.error("Clerk error | case_doc_id=%s | %s", cd["id"], exc)
            return cd["id"], str(exc)

        db.set_verifier_status(cd["id"], "running")
        try:
            if has_analysis:
                audit = run_verifier(
                    model=model,
                    party_role=cd["party_role"],
                    document_type=cd["document_type"],
                    submission=submission,
                    pre_extracted_data=analysis_row,
                )
            else:
                raw_text = _get_document_text(cd["doc_id"])
                audit = run_verifier(
                    model=model,
                    party_role=cd["party_role"],
                    document_type=cd["document_type"],
                    submission=submission,
                    document_text=raw_text,
                )
            db.save_verifier_output(cd["id"], audit.model_dump_json())
        except Exception as exc:
            db.set_verifier_status(cd["id"], "error")
            log.warning("Verifier error (non-fatal) | case_doc_id=%s | %s", cd["id"], exc)

        return cd["id"], None

    with ThreadPoolExecutor(max_workers=min(len(case_docs), 4)) as pool:
        futures = {pool.submit(_clerk_then_verify, cd): cd for cd in case_docs}
        for fut in as_completed(futures):
            _, err = fut.result()
            if err:
                errors.append(err)

    if errors:
        db.update_case_status(case_id, "error", "; ".join(errors))
        raise RuntimeError(f"Clerk stage failed for case {case_id}: {errors}")

    try:
        fresh_docs = db.get_case_documents(case_id)
        submissions = _merge_clerk_outputs(fresh_docs)
        if submissions:
            audit = run_citation_auditor(model=model, submissions=submissions)
            db.save_citation_audit(case_id, audit.model_dump_json())
    except Exception as exc:
        log.warning("Citation Auditor failed (non-fatal) | case_id=%s | %s", case_id, exc)

    db.update_case_status(case_id, "verifier_done")
    log.info("Pipeline CLERK+VERIFY DONE (LEGACY) | case_id=%s", case_id)


def run_pipeline_procedural(case_id: int):
    """
    LEGACY: Procedural analysis is now embedded in the Registrar stage.
    This function reads the adversarial_matrix and synthesises a sifted_matrix
    from the embedded per-issue procedural flags, preserving backward compatibility.
    Status: procedural_running → procedural_done
    """
    log.info("Pipeline PROCEDURAL (LEGACY COMPAT) START | case_id=%s", case_id)

    result = db.get_case_result(case_id)
    if not result or not result.get("adversarial_matrix"):
        db.update_case_status(case_id, "error", "No adversarial matrix found.")
        raise ValueError(f"Case {case_id}: adversarial_matrix not found.")

    db.update_case_status(case_id, "procedural_running")

    matrix = AdversarialMatrix.model_validate_json(result["adversarial_matrix"])

    issues_to_proceed = [i.issue_id for i in matrix.framed_issues if i.proceed]
    issues_flagged    = [i.issue_id for i in matrix.framed_issues if not i.proceed]

    # If no procedural flags are embedded (old matrix), mark all as proceed
    if not any(not i.proceed for i in matrix.framed_issues):
        issues_to_proceed = [i.issue_id for i in matrix.framed_issues]
        issues_flagged = []

    sifted = {
        "adversarial_matrix": matrix.model_dump(),
        "procedural_analysis": {
            "issues_to_proceed": issues_to_proceed,
            "issues_flagged": issues_flagged,
        },
    }
    db.save_sifted_matrix(case_id, json.dumps(sifted))
    db.update_case_status(case_id, "procedural_done")
    log.info(
        "Pipeline PROCEDURAL (COMPAT) DONE | case_id=%s | proceed=%d | flagged=%d",
        case_id, len(issues_to_proceed), len(issues_flagged),
    )


def run_pipeline_drafter(case_id: int, forum: str = "", jurisdiction_style: str = "indian_high_court"):
    """
    LEGACY: The Drafter is now a template renderer called automatically at the end
    of run_pipeline_judge(). This function is retained for backward compatibility
    but simply calls the template renderer if a DraftCourtOrder exists.
    """
    log.info("Pipeline DRAFTER (LEGACY) START | case_id=%s", case_id)

    result = db.get_case_result(case_id)
    if not result or not result.get("draft_court_order"):
        db.update_case_status(case_id, "error", "No draft court order found.")
        raise ValueError(f"Case {case_id}: draft_court_order not found.")

    db.update_case_status(case_id, "drafter_running")

    case = db.get_case(case_id)
    case_title = case["title"]
    _forum = forum or case_title

    draft_order = DraftCourtOrder.model_validate_json(result["draft_court_order"])
    formal_order = run_drafter(
        model=case["model"],
        case_title=case_title,
        forum=_forum,
        jurisdiction_style=jurisdiction_style,
        draft_order=draft_order,
    )

    db.save_formal_court_order(case_id, formal_order.model_dump_json())
    db.update_case_status(case_id, "complete")
    log.info("Pipeline DRAFTER (LEGACY) DONE | case_id=%s", case_id)
    return formal_order
