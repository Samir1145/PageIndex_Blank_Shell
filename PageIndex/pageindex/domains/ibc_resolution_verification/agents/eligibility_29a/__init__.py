"""
eligibility_29a — Section 29A Eligibility Verification Agent

Verifies resolution applicant eligibility under Section 29A of IBC 2016.
"""

from .agent import (
    run_section_29a_check,
    run_section_29a_check_sync,
    check_consortium_eligibility,
    EligibilityCheckOutput,
)

__all__ = [
    "run_section_29a_check",
    "run_section_29a_check_sync",
    "check_consortium_eligibility",
    "EligibilityCheckOutput",
]
