"""
liquidation_calculator.py — IBC Section 53(1) Liquidation Waterfall Calculator
==============================================================================
Implements the distribution waterfall for liquidation proceeds per Section 53(1):

Priority Order:
(a) Costs of insolvency resolution + RP fees
(b) Workmen dues (24 months prior to liquidation)
(c) Employees (other than workmen)
(d) Secured creditors (where realization < workmen dues per proviso)
(e) Wages, PF (any period before above)
(f) Financial creditors (unsecured)
(g) Government dues (2 years)
(h) Any remaining debts
(i) Equity shareholders

Usage:
    from liquidation_calculator import LiquidationCalculator
    calc = LiquidationCalculator(total_realization=10000000)
    calc.add_claims(claims_list)
    result = calc.calculate()
"""

from typing import List, Optional, Dict
from dataclasses import dataclass, field
from decimal import Decimal, ROUND_HALF_UP


@dataclass
class CreditorClaim:
    """Represents a single creditor claim."""
    creditor_name: str
    creditor_class: str  # Use CreditorClass enum values
    claim_amount: float
    admitted_amount: Optional[float] = None
    is_secured: bool = False
    security_value: Optional[float] = None


@dataclass
class WaterfallStep:
    """One step in the waterfall distribution."""
    priority: int
    creditor_class: str
    description: str
    time_limit: Optional[str] = None
    is_secured: bool = False
    total_claims: float = 0.0
    amount_distributed: float = 0.0
    deficiency: float = 0.0
    is_satisfied: bool = False


class LiquidationCalculator:
    """
    Calculate liquidation distribution per Section 53(1) of IBC 2016.

    The waterfall follows strict priority - lower priority classes only
    receive distribution if higher priority classes are paid in full.
    """

    # Section 53(1) priority order
    PRIORITY_ORDER = [
        (1, "insolvency_costs", "Costs of insolvency resolution process", None, False),
        (2, "workmen_24months", "Workmen dues for 24 months prior to liquidation", "24 months", True),
        (3, "employees_other", "Employees (other than workmen) dues", None, False),
        (4, "secured_workmen", "Secured creditors (where asset security < workmen dues)", None, True),
        (5, "wages_pf", "Wages and PF for period before above", None, False),
        (6, "financial_creditors", "Financial creditors (unsecured)", None, False),
        (7, "operational_creditors", "Operational creditors", None, False),
        (8, "government_dues", "Central/State Government dues (2 years)", "2 years", False),
        (9, "other_debts", "Any remaining debts", None, False),
        (10, "equity", "Equity shareholders (residual)", None, False),
    ]

    def __init__(self, total_realization: float):
        """
        Initialize calculator with total liquidation realization.

        Args:
            total_realization: Expected amount from liquidating all assets
        """
        self.total_realization = Decimal(str(total_realization))
        self.remaining_funds = Decimal(str(total_realization))
        self.claims: List[CreditorClaim] = []
        self.steps: Dict[str, WaterfallStep] = {}
        self._init_steps()

    def _init_steps(self):
        """Initialize waterfall steps from priority order."""
        for priority, class_code, description, time_limit, is_secured in self.PRIORITY_ORDER:
            self.steps[class_code] = WaterfallStep(
                priority=priority,
                creditor_class=class_code,
                description=description,
                time_limit=time_limit,
                is_secured=is_secured,
                total_claims=0.0,
                amount_distributed=0.0,
                deficiency=0.0,
                is_satisfied=False
            )

    def add_claim(self, claim: CreditorClaim):
        """Add a single creditor claim."""
        self.claims.append(claim)

    def add_claims(self, claims: List[CreditorClaim]):
        """Add multiple creditor claims."""
        self.claims.extend(claims)

    def set_insolvency_costs(self, costs: float):
        """Set insolvency resolution costs (always priority 1)."""
        self.steps["insolvency_costs"].total_claims = costs

    def _aggregate_claims_by_class(self) -> Dict[str, float]:
        """Aggregate all claims by creditor class."""
        aggregated: Dict[str, float] = {step: 0.0 for step in self.steps.keys()}

        for claim in self.claims:
            admitted = claim.admitted_amount or claim.claim_amount

            # Map claim class to waterfall step
            if claim.creditor_class in aggregated:
                aggregated[claim.creditor_class] += admitted

        return aggregated

    def calculate(self) -> Dict:
        """
        Execute the waterfall calculation.

        Returns:
            Dictionary containing full waterfall results and per-class distributions
        """
        # Aggregate claims
        aggregated = self._aggregate_claims_by_class()
        for class_code, total in aggregated.items():
            if class_code in self.steps:
                self.steps[class_code].total_claims = total

        # Process each step in priority order
        results = []

        for priority, class_code, description, time_limit, is_secured in self.PRIORITY_ORDER:
            step = self.steps[class_code]
            amount_available = self.remaining_funds
            amount_required = Decimal(str(step.total_claims))

            if amount_available >= amount_required:
                # Full payment
                step.amount_distributed = float(step.total_claims)
                step.deficiency = 0.0
                step.is_satisfied = True
                self.remaining_funds -= amount_required
            elif amount_available > 0:
                # Partial payment
                step.amount_distributed = float(amount_available)
                step.deficiency = float(amount_required - amount_available)
                step.is_satisfied = False
                self.remaining_funds = Decimal('0')
            else:
                # No payment possible
                step.amount_distributed = 0.0
                step.deficiency = float(amount_required)
                step.is_satisfied = False

            results.append({
                "priority": step.priority,
                "class": step.creditor_class,
                "description": step.description,
                "total_claims": step.total_claims,
                "amount_distributed": step.amount_distributed,
                "deficiency": step.deficiency,
                "is_satisfied": step.is_satisfied,
                "payment_percentage": round(
                    (step.amount_distributed / step.total_claims * 100), 2
                ) if step.total_claims > 0 else 0
            })

        return {
            "total_realization": float(self.total_realization),
            "total_distributed": float(self.total_realization - self.remaining_funds),
            "remaining_funds": float(self.remaining_funds),
            "distribution_percentage": round(
                float((self.total_realization - self.remaining_funds) / self.total_realization * 100), 2
            ),
            "waterfall_steps": results,
            "by_class": {step.creditor_class: {
                "total_claims": step.total_claims,
                "distributed": step.amount_distributed,
                "deficiency": step.deficiency,
                "satisfied": step.is_satisfied
            } for step in self.steps.values()}
        }

    def compare_with_plan(self, plan_payouts: Dict[str, float]) -> Dict:
        """
        Compare liquidation waterfall with resolution plan payouts.

        Args:
            plan_payouts: Dict mapping creditor class to proposed plan payout

        Returns:
            Comparison showing if plan is better/worse than liquidation per class
        """
        waterfall_result = self.calculate()
        comparisons = []

        for step_result in waterfall_result["waterfall_steps"]:
            class_code = step_result["class"]
            liquidation_amount = step_result["amount_distributed"]
            plan_amount = plan_payouts.get(class_code, 0.0)

            is_better = plan_amount >= liquidation_amount
            difference = plan_amount - liquidation_amount
            pct_difference = (difference / liquidation_amount * 100) if liquidation_amount > 0 else 0

            comparisons.append({
                "class": class_code,
                "description": step_result["description"],
                "liquidation_value": liquidation_amount,
                "plan_value": plan_amount,
                "difference": round(difference, 2),
                "is_better_than_liquidation": is_better,
                "percentage_difference": round(pct_difference, 2)
            })

        # Overall assessment
        total_liquidation = waterfall_result["total_distributed"]
        total_plan = sum(plan_payouts.values())

        return {
            "per_class_comparison": comparisons,
            "total_liquidation_value": total_liquidation,
            "total_plan_value": total_plan,
            "plan_vs_liquidation_ratio": round(total_plan / total_liquidation, 4) if total_liquidation > 0 else 0,
            "plan_is_better": total_plan >= total_liquidation,
            "overall_difference": round(total_plan - total_liquidation, 2)
        }

    def get_liquidation_value_for_creditor_class(self, class_code: str) -> float:
        """Get the liquidation value for a specific creditor class."""
        self.calculate()  # Ensure calculation is done
        if class_code in self.steps:
            return self.steps[class_code].amount_distributed
        return 0.0


def calculate_sample_waterfall():
    """Example usage with sample data."""
    # Corporate Debtor: Sample Ltd
    # Total asset realization: 10 Crores

    calc = LiquidationCalculator(total_realization=100000000)  # 10 Crores

    # Set insolvency costs (RP fees, legal, etc.)
    calc.set_insolvency_costs(1500000)  # 15 Lakhs

    # Add creditor claims
    claims = [
        # Workmen (24 months)
        CreditorClaim("Workmen Group A", "workmen_24months", 2500000),
        CreditorClaim("Workmen Group B", "workmen_24months", 1500000),

        # Other employees
        CreditorClaim("Staff Salaries", "employees_other", 3000000),

        # Secured creditor
        CreditorClaim("Bank A (Secured)", "secured_workmen", 50000000, is_secured=True, security_value=40000000),

        # Financial creditors
        CreditorClaim("Bank B (Unsecured)", "financial_creditors", 25000000),
        CreditorClaim("NBFC Loan", "financial_creditors", 10000000),
        CreditorClaim("Bondholders", "financial_creditors", 15000000),

        # Operational creditors
        CreditorClaim("Supplier A", "operational_creditors", 8000000),
        CreditorClaim("Supplier B", "operational_creditors", 5000000),
        CreditorClaim("Service Providers", "operational_creditors", 3000000),

        # Government dues
        CreditorClaim("GST Dues", "government_dues", 4000000),
        CreditorClaim("Income Tax", "government_dues", 2500000),

        # Other debts
        CreditorClaim("Trade Creditors", "other_debts", 2000000),

        # Equity
        CreditorClaim("Equity Shareholders", "equity", 50000000),  # Will get nothing
    ]

    calc.add_claims(claims)

    # Calculate waterfall
    result = calc.calculate()

    print("=" * 80)
    print("LIQUIDATION WATERFALL CALCULATION")
    print("=" * 80)
    print(f"\nTotal Realization: ₹{result['total_realization']:,.2f}")
    print(f"Total Distributed: ₹{result['total_distributed']:,.2f}")
    print(f"Remaining Funds: ₹{result['remaining_funds']:,.2f}")
    print(f"\nDistribution: {result['distribution_percentage']}%")

    print("\n" + "-" * 80)
    print(f"{'Priority':<8} {'Class':<25} {'Claims':>15} {'Distributed':>15} {'% Paid':>10}")
    print("-" * 80)

    for step in result['waterfall_steps']:
        print(f"{step['priority']:<8} {step['class']:<25} "
              f"₹{step['total_claims']:>12,.0f} ₹{step['amount_distributed']:>12,.0f} "
              f"{step['payment_percentage']:>8.1f}%")

    # Compare with a sample resolution plan
    print("\n" + "=" * 80)
    print("COMPARISON WITH RESOLUTION PLAN")
    print("=" * 80)

    sample_plan = {
        "insolvency_costs": 1500000,
        "workmen_24months": 4000000,
        "employees_other": 3000000,
        "secured_workmen": 45000000,  # Haircut on secured
        "financial_creditors": 35000000,  # Haircut
        "operational_creditors": 16000000,  # Almost full
        "government_dues": 6500000,  # Full
        "other_debts": 1000000,  # Haircut
        "equity": 0,  # Nothing
    }

    comparison = calc.compare_with_plan(sample_plan)

    print(f"\nPlan Total: ₹{comparison['total_plan_value']:,.2f}")
    print(f"Liquidation Total: ₹{comparison['total_liquidation_value']:,.2f}")
    print(f"Ratio: {comparison['plan_vs_liquidation_ratio']:.4f}")
    print(f"Plan is better: {comparison['plan_is_better']}")

    return result


if __name__ == "__main__":
    calculate_sample_waterfall()
