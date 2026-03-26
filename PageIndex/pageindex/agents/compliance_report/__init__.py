"""
compliance_report — Compliance Report Generator

Generates formatted verification reports from IBC pipeline results.
"""

from .agent import generate_compliance_report

__all__ = [
    "generate_compliance_report",
]
