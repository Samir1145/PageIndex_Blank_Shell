"""
Unit tests for liquidation_calculator.py
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pageindex.liquidation_calculator import LiquidationCalculator, CreditorClaim


class TestLiquidationCalculator(unittest.TestCase):
    """Test liquidation waterfall calculation."""

    def test_basic_calculation(self):
        """Test basic liquidation waterfall calculation."""
        calc = LiquidationCalculator(total_realization=10000000)

        # Add claims in priority order
        calc.add_claim(CreditorClaim(
            creditor_name="Insolvency Costs",
            creditor_class="insolvency_costs",
            claim_amount=100000,
            admitted_amount=100000,
            is_secured=False
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Workmen Dues",
            creditor_class="workmen_24months",
            claim_amount=500000,
            admitted_amount=500000,
            is_secured=False
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Bank of India",
            creditor_class="financial_creditors",
            claim_amount=5000000,
            admitted_amount=5000000,
            is_secured=True
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Operational Creditor",
            creditor_class="operational_creditors",
            claim_amount=2000000,
            admitted_amount=2000000,
            is_secured=False
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Equity",
            creditor_class="equity",
            claim_amount=2400000,
            admitted_amount=2400000,
            is_secured=False
        ))

        waterfall = calc.calculate()

        # Verify calculations
        self.assertEqual(waterfall['total_realization'], 10000000)
        # Key is 'by_class', not 'creditor_classes'
        self.assertEqual(len(waterfall['by_class']), 10)  # All 10 priority classes exist

        # Check priority order is maintained
        classes = waterfall['by_class']
        self.assertEqual(classes['insolvency_costs']['distributed'], 100000)
        self.assertEqual(classes['workmen_24months']['distributed'], 500000)
        self.assertEqual(classes['financial_creditors']['distributed'], 5000000)
        # Check that operational creditors get their full claim (2M)
        # since there's enough money after higher priority classes
        self.assertEqual(classes['operational_creditors']['distributed'], 2000000)

    def test_full_payment_scenario(self):
        """Test scenario where all creditors get full payment."""
        calc = LiquidationCalculator(total_realization=20000000)

        calc.add_claim(CreditorClaim(
            creditor_name="Bank of India",
            creditor_class="financial_creditors",
            claim_amount=10000000,
            admitted_amount=10000000,
            is_secured=True
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Operational Creditor",
            creditor_class="operational_creditors",
            claim_amount=5000000,
            admitted_amount=5000000,
            is_secured=False
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Equity",
            creditor_class="equity",
            claim_amount=5000000,
            admitted_amount=5000000,
            is_secured=False
        ))

        waterfall = calc.calculate()

        # All should get 100% in full payment scenario
        classes = waterfall['by_class']
        self.assertEqual(classes['financial_creditors']['satisfied'], True)
        self.assertEqual(classes['operational_creditors']['satisfied'], True)
        self.assertEqual(classes['equity']['satisfied'], True)

    def test_insolvency_costs_paid_first(self):
        """Test that insolvency costs are always paid first."""
        calc = LiquidationCalculator(total_realization=100000)

        # Large equity claim that would normally get nothing
        calc.add_claim(CreditorClaim(
            creditor_name="Equity",
            creditor_class="equity",
            claim_amount=10000000,
            admitted_amount=10000000,
            is_secured=False
        ))

        # Small insolvency costs
        calc.add_claim(CreditorClaim(
            creditor_name="Insolvency Costs",
            creditor_class="insolvency_costs",
            claim_amount=50000,
            admitted_amount=50000,
            is_secured=False
        ))

        waterfall = calc.calculate()

        classes = waterfall['by_class']
        # Insolvency costs should get full amount even though total realization is small
        self.assertEqual(classes['insolvency_costs']['distributed'], 50000)
        # Equity should get nothing (or maybe remaining after other priority classes)
        # In this case, equity gets 50000 because it's in priority 10
        self.assertEqual(classes['equity']['satisfied'], False)

    def test_partial_recovery_rates(self):
        """Test recovery rate calculations."""
        calc = LiquidationCalculator(total_realization=3000000)

        calc.add_claim(CreditorClaim(
            creditor_name="Bank",
            creditor_class="financial_creditors",
            claim_amount=10000000,
            admitted_amount=8000000,
            is_secured=True
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Operational",
            creditor_class="operational_creditors",
            claim_amount=5000000,
            admitted_amount=4000000,
            is_secured=False
        ))

        calc.add_claim(CreditorClaim(
            creditor_name="Equity",
            creditor_class="equity",
            claim_amount=1000000,
            admitted_amount=1000000,
            is_secured=False
        ))

        waterfall = calc.calculate()

        classes = waterfall['by_class']
        # Financial creditors: 3000000 distributed / 8000000 admitted = 37.5%
        recovery_rate = (classes['financial_creditors']['distributed'] /
                         classes['financial_creditors']['total_claims'])
        self.assertAlmostEqual(recovery_rate, 0.375, places=2)

    def test_empty_claims(self):
        """Test calculation with no claims."""
        calc = LiquidationCalculator(total_realization=1000000)
        waterfall = calc.calculate()

        self.assertEqual(len(waterfall['by_class']), 10)  # 10 priority classes, all empty
        self.assertEqual(waterfall['remaining_funds'], 1000000)


if __name__ == '__main__':
    unittest.main(verbosity=2)
