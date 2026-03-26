"""
Intake agent module for IBC Resolution Plan Verification Pipeline.
"""

from pageindex.agents.intake.agent import run_intake_agent, run_intake_agent_sync
from pageindex.agents.intake.schema import IntakeOutput

__all__ = ["run_intake_agent", "run_intake_agent_sync", "IntakeOutput"]
