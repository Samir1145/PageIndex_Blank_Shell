"""
agents/__init__.py
~~~~~~~~~~~~~~~~~~
Re-exports every pipeline agent function so pipeline.py can do:

    from pageindex.agents import run_analyst, run_registrar, ...

The real implementations live in each agent's subfolder:

    agents/analyst/agent.py                     →  run_analyst()                    [NEW — replaces clerk+verifier]
    agents/clerk/agent.py                       →  run_clerk()                      [legacy]
    agents/verifier/agent.py                    →  run_verifier()                   [legacy]
    agents/citation_auditor/agent.py            →  run_citation_auditor()
    agents/registrar/agent.py                   →  run_registrar()                  [now absorbs procedural]
    agents/devils_advocate/agent.py             →  run_devils_advocate()
    agents/judge/agent.py                       →  run_judge()                      [NEW — single-call]
                                                →  run_judge_on_issue()             [legacy]
                                                →  run_judge_final_order()          [legacy]
    agents/drafter/agent.py                     →  run_drafter()                   [now template renderer, no LLM]
    agents/resolution_plan_extractor/agent.py   →  run_resolution_plan_extractor()  [3-pass IBC RP extraction]
    agents/doc_extractor/agent.py               →  run_doc_extractor()              [legacy court plaint extractor]
"""

from .analyst.agent                       import run_analyst
from .resolution_plan_extractor.agent     import run_resolution_plan_extractor
from .doc_extractor.agent                 import run_doc_extractor
from .clerk.agent              import run_clerk
from .verifier.agent           import run_verifier
from .citation_auditor.agent   import run_citation_auditor
from .registrar.agent          import run_registrar
from .devils_advocate.agent    import run_devils_advocate
from .judge.agent              import run_judge, run_judge_on_issue, run_judge_final_order
from .drafter.agent            import run_drafter
from .note_builder.agent       import run_note_builder
from .facts_extractor.agent      import run_facts_extractor
from .citations_extractor.agent  import run_citations_extractor
from .issues_extractor.agent     import run_issues_extractor
from .prayers_extractor.agent    import run_prayers_extractor
from .plaint_extractor.agent     import run_plaint_extractor
from .doc_chat.agent             import run_doc_chat
from .case_counsel.agent         import run_case_counsel
from .timeline.agent             import run_timeline_extractor
from .intake.agent               import run_intake_agent, run_intake_agent_sync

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
