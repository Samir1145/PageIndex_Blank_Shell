"""
reg38_compliance — Regulation 38 Compliance Verification Agent

Verifies resolution plan contents per Regulation 38 of IBBI Regulations 2016.
"""

from .agent import (
    run_reg38_compliance_check,
    run_reg38_compliance_check_sync,
    Reg38ComplianceOutput,
)

__all__ = [
    "run_reg38_compliance_check",
    "run_reg38_compliance_check_sync",
    "Reg38ComplianceOutput",
]
