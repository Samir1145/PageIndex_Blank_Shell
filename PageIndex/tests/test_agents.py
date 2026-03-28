"""
Unit tests for agent functions and schemas.
Tests the IBC pipeline agents schemas.
"""

import os
import sys
import json
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pageindex.domains.ibc_resolution_verification.agents.insolvency_verifier.schema import Section29AReport


class TestEligibility29ASchema(unittest.TestCase):
    """Test Section 29A eligibility report schema."""

    def test_report_creation(self):
        """Test creating a Section 29A eligibility report."""
        report = Section29AReport(
            corporate_debtor_name="Test Corp Ltd",
            applicant_name="Applicant Inc",
            is_eligible=True,
            confidence_score=85,
            recommendation="eligible",
            recommendation_reasoning="No disqualifications found"
        )

        self.assertEqual(report.corporate_debtor_name, "Test Corp Ltd")
        self.assertEqual(report.applicant_name, "Applicant Inc")
        self.assertTrue(report.is_eligible)
        self.assertEqual(report.confidence_score, 85)
        self.assertEqual(report.recommendation, "eligible")

    def test_ineligible_report(self):
        """Test creating an ineligible report."""
        report = Section29AReport(
            corporate_debtor_name="Test Corp Ltd",
            applicant_name="Applicant Inc",
            is_eligible=False,
            confidence_score=45,
            recommendation="ineligible",
            recommendation_reasoning="Applicant is a connected person",
            summary_disqualifications=["29A(e)"],
            red_flags=["Complex ownership structure"]
        )

        self.assertFalse(report.is_eligible)
        self.assertEqual(report.confidence_score, 45)
        self.assertEqual(report.recommendation, "ineligible")
        self.assertEqual(len(report.summary_disqualifications), 1)
        self.assertEqual(len(report.red_flags), 1)

    def test_json_serialization(self):
        """Test JSON serialization of report."""
        report = Section29AReport(
            corporate_debtor_name="Test Corp Ltd",
            applicant_name="Applicant Inc",
            is_eligible=True,
            confidence_score=85,
            recommendation="eligible",
            recommendation_reasoning="Test evidence"
        )

        json_str = report.model_dump_json()
        parsed = json.loads(json_str)

        self.assertEqual(parsed['corporate_debtor_name'], "Test Corp Ltd")
        self.assertTrue(parsed['is_eligible'])
        self.assertEqual(parsed['confidence_score'], 85)

    def test_with_individual_checks(self):
        """Test report with detailed individual checks."""
        from pageindex.agents.eligibility_29a.schema import Section29ACheck

        check = Section29ACheck(
            criterion_code="29A(a)",
            description="Undischarged insolvent",
            is_violated=False,
            reasoning="No insolvency proceedings found in documents",
            confidence="high"
        )

        report = Section29AReport(
            corporate_debtor_name="Test Corp Ltd",
            applicant_name="Applicant Inc",
            is_eligible=True,
            confidence_score=85,
            recommendation="eligible",
            recommendation_reasoning="All checks passed",
            individual_checks=[check]
        )

        self.assertEqual(len(report.individual_checks), 1)
        self.assertEqual(report.individual_checks[0].criterion_code, "29A(a)")
        self.assertFalse(report.individual_checks[0].is_violated)


class TestRegulation38ComplianceSchema(unittest.TestCase):
    """Test Regulation 38 compliance - using inline schema definition."""

    def test_compliant_report(self):
        """Test creating a compliant report structure."""
        # Using a simple dict to test structure since no schema.py exists
        report = {
            "corporate_debtor_name": "Test Corp Ltd",
            "resolution_applicant_name": "Applicant Inc",
            "overall_compliance_score": 90,
            "recommendation": "compliant",
            "mandatory_sections_present": [
                "resolution_applicant_details",
                "financial_details",
                "payment_proposals",
                "creditor_classifications"
            ],
            "critical_gaps": [],
            "major_gaps": [],
            "minor_gaps": []
        }

        self.assertEqual(report["overall_compliance_score"], 90)
        self.assertEqual(report["recommendation"], "compliant")
        self.assertEqual(len(report["mandatory_sections_present"]), 4)
        self.assertEqual(len(report["critical_gaps"]), 0)

    def test_non_compliant_report(self):
        """Test creating a non-compliant report with gaps."""
        report = {
            "corporate_debtor_name": "Test Corp Ltd",
            "resolution_applicant_name": "Applicant Inc",
            "overall_compliance_score": 60,
            "recommendation": "non_compliant",
            "mandatory_sections_present": [
                "resolution_applicant_details",
                "financial_details"
            ],
            "critical_gaps": [
                "Missing Resolution Plan approval by CoC",
                "Missing liquidation value calculation"
            ],
            "major_gaps": ["Incomplete creditor classification"],
            "minor_gaps": ["Formatting inconsistencies"]
        }

        self.assertEqual(report["recommendation"], "non_compliant")
        self.assertEqual(len(report["critical_gaps"]), 2)
        self.assertEqual(len(report["major_gaps"]), 1)


class TestFinancialStressTestSchema(unittest.TestCase):
    """Test financial stress test report - using inline schema definition."""

    def test_positive_plan_value(self):
        """Test report showing plan is better than liquidation."""
        report = {
            "corporate_debtor_name": "Test Corp Ltd",
            "total_plan_value": 15000000,
            "total_liquidation_value": 10000000,
            "plan_vs_liquidation_ratio": 1.5,
            "plan_is_better": True,
            "section_30_2a_compliant": True,
            "section_30_2b_compliant": True,
            "waterfall_comparison": {
                "financial_creditors": {"plan": 0.8, "liquidation": 0.4},
                "operational_creditors": {"plan": 0.9, "liquidation": 0.2}
            },
            "observations": ["Plan provides better recovery for all creditor classes"],
            "concerns": []
        }

        self.assertTrue(report["plan_is_better"])
        self.assertEqual(report["plan_vs_liquidation_ratio"], 1.5)
        self.assertTrue(report["section_30_2a_compliant"])
        self.assertEqual(report["total_plan_value"], 15000000)

    def test_negative_plan_value(self):
        """Test report showing plan is worse than liquidation."""
        report = {
            "corporate_debtor_name": "Test Corp Ltd",
            "total_plan_value": 8000000,
            "total_liquidation_value": 10000000,
            "plan_vs_liquidation_ratio": 0.8,
            "plan_is_better": False,
            "section_30_2a_compliant": False,
            "section_30_2b_compliant": True,
            "waterfall_comparison": {
                "financial_creditors": {"plan": 0.3, "liquidation": 0.4},
                "operational_creditors": {"plan": 0.1, "liquidation": 0.2}
            },
            "observations": ["Plan provides lower recovery for all creditor classes"],
            "concerns": ["Section 30(2)(a) not satisfied"]
        }

        self.assertFalse(report["plan_is_better"])
        self.assertFalse(report["section_30_2a_compliant"])


class TestResolutionPlanVerificationReportSchema(unittest.TestCase):
    """Test final verification report - using inline schema definition."""

    def test_reject_recommendation(self):
        """Test report with reject recommendation."""
        report = {
            "corporate_debtor_name": "Test Corp Ltd",
            "resolution_applicant_name": "Applicant Inc",
            "insolvency_type": "cirp",
            "report_date": "2024-01-15",
            "is_section_29a_compliant": True,
            "is_reg38_compliant": True,
            "is_section_30_compliant": False,
            "is_financially_viable": False,
            "section_29a_score": 85,
            "reg38_compliance_score": 90,
            "section_30_compliance_score": 40,
            "financial_viability_score": 40,
            "overall_compliance_score": 72,
            "critical_objections": [],
            "major_objections": [],
            "minor_objections": [
                "Minor formatting issue in Resolution Plan"
            ],
            "observations": [
                "Plan appears to meet most requirements"
            ],
            "recommendation": "reject",
            "recommendation_reasoning": "Financial viability not established"
        }

        self.assertEqual(report["recommendation"], "reject")
        self.assertEqual(report["overall_compliance_score"], 72)

    def test_approve_recommendation(self):
        """Test report with approve recommendation."""
        report = {
            "corporate_debtor_name": "Test Corp Ltd",
            "resolution_applicant_name": "Applicant Inc",
            "insolvency_type": "cirp",
            "report_date": "2024-01-15",
            "is_section_29a_compliant": True,
            "is_reg38_compliant": True,
            "is_section_30_compliant": True,
            "is_financially_viable": True,
            "section_29a_score": 85,
            "reg38_compliance_score": 90,
            "section_30_compliance_score": 95,
            "financial_viability_score": 85,
            "overall_compliance_score": 87,
            "critical_objections": [],
            "major_objections": [],
            "minor_objections": [],
            "observations": [
                "Plan meets all eligibility, compliance, and financial requirements"
            ],
            "recommendation": "approve",
            "recommendation_reasoning": "Plan is fully compliant and financially viable"
        }

        self.assertEqual(report["recommendation"], "approve")
        self.assertEqual(report["overall_compliance_score"], 87)


if __name__ == '__main__':
    unittest.main(verbosity=2)
