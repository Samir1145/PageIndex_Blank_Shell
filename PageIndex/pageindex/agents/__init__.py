"""
agents/__init__.py (Compatibility Layer)
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
Re-exports every pipeline agent function from the new domain-based structure.

This provides backward compatibility so pipeline.py can continue to do:

    from pageindex.agents import run_analyst, run_registrar, ...

The real implementations now live in domain-specific folders under:

    domains/legal_adjudication/agents/
    domains/ibc_resolution_verification/agents/
    domains/contract_analysis/agents/
    domains/document_analysis/agents/
"""

# Legal Adjudication Domain
from pageindex.domains.legal_adjudication.agents.analyst.agent import run_analyst
from pageindex.domains.legal_adjudication.agents.registrar.agent import run_registrar
from pageindex.domains.legal_adjudication.agents.citation_auditor.agent import run_citation_auditor
from pageindex.domains.legal_adjudication.agents.citations_extractor.agent import run_citations_extractor
from pageindex.domains.legal_adjudication.agents.clerk.agent import run_clerk
from pageindex.domains.legal_adjudication.agents.verifier.agent import run_verifier
from pageindex.domains.legal_adjudication.agents.devils_advocate.agent import run_devils_advocate
from pageindex.domains.legal_adjudication.agents.judge.agent import run_judge, run_judge_on_issue, run_judge_final_order
from pageindex.domains.legal_adjudication.agents.drafter.agent import run_drafter
from pageindex.domains.legal_adjudication.agents.issues_extractor.agent import run_issues_extractor
from pageindex.domains.legal_adjudication.agents.case_counsel.agent import run_case_counsel
from pageindex.domains.legal_adjudication.agents.timeline.agent import run_timeline_extractor

# IBC Resolution Verification Domain
from pageindex.domains.ibc_resolution_verification.agents.intake.agent import run_intake_agent, run_intake_agent_sync
from pageindex.domains.ibc_resolution_verification.agents.resolution_plan_extractor.agent import run_resolution_plan_extractor
from pageindex.domains.ibc_resolution_verification.agents.eligibility_29a.agent import run_section_29a_check_sync

# Document Analysis Domain
from pageindex.domains.document_analysis.agents.doc_extractor.agent import run_doc_extractor
from pageindex.domains.document_analysis.agents.note_builder.agent import run_note_builder
from pageindex.domains.document_analysis.agents.doc_chat.agent import run_doc_chat
from pageindex.domains.document_analysis.agents.facts_extractor.agent import run_facts_extractor
from pageindex.domains.document_analysis.agents.prayers_extractor.agent import run_prayers_extractor
from pageindex.domains.document_analysis.agents.plaint_extractor.agent import run_plaint_extractor

__all__ = [
    "run_analyst",
    "run_resolution_plan_extractor",
    "run_clerk",
    "run_verifier",
    "run_citation_auditor",
    "run_registrar",
    "run_devils_advocate",
    "run_judge",
    "run_judge_on_issue",
    "run_judge_final_order",
    "run_drafter",
    "run_note_builder",
    "run_facts_extractor",
    "run_citations_extractor",
    "run_issues_extractor",
    "run_prayers_extractor",
    "run_plaint_extractor",
    "run_doc_extractor",
    "run_doc_chat",
    "run_case_counsel",
    "run_timeline_extractor",
    "run_intake_agent",
    "run_intake_agent_sync",
]
