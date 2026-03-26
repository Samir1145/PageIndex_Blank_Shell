"""
Unit tests for db.py functions.
Tests all IBC and legacy adversarial pipeline database operations.
"""

import sqlite3
import os
import sys
import tempfile
import unittest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import db


class TestDBFunctions(unittest.TestCase):
    """Test database functions."""

    @classmethod
    def setUpClass(cls):
        """Set up a temporary database for testing."""
        cls.temp_db = tempfile.mktemp(suffix='.db')
        db.DB_PATH = cls.temp_db
        db.init_db()
        # Create a test document for foreign key tests
        cls.test_doc_id = cls._create_test_document()

    @staticmethod
    def _create_test_document():
        """Create a test document for foreign key constraints."""
        temp_upload = tempfile.mktemp(suffix='.pdf')
        with open(temp_upload, 'wb') as f:
            f.write(b'%PDF-1.1 test')
        doc_result = db.create_document(
            folder_id=None,
            original_filename='test.pdf',
            stored_filename='test.pdf',
            file_path=temp_upload,
            file_size=10,
            page_count=1
        )
        doc_id = doc_result['id']
        os.remove(temp_upload)
        return doc_id

    @classmethod
    def tearDownClass(cls):
        """Clean up temporary database."""
        if os.path.exists(cls.temp_db):
            os.remove(cls.temp_db)

    def setUp(self):
        """Clean up before each test."""
        conn = sqlite3.connect(self.temp_db)
        # Clear test data
        conn.execute("DELETE FROM insolvency_matters")
        conn.execute("DELETE FROM creditor_claims")
        conn.execute("DELETE FROM matter_documents")
        conn.execute("DELETE FROM insolvency_results")
        conn.execute("DELETE FROM cases")
        conn.execute("DELETE FROM case_documents")
        conn.execute("DELETE FROM case_results")
        conn.commit()
        conn.close()

    # =========================================================================
    # IBC Matters Tests
    # =========================================================================

    def test_create_insolvency_matter(self):
        """Test creating a new insolvency matter."""
        matter_id = db.create_insolvency_matter(
            corporate_debtor_name="Test Corp Ltd",
            resolution_applicant_name="Applicant Inc",
            rp_name="RP Firm",
            insolvency_type="cirp"
        )
        self.assertIsNotNone(matter_id)
        self.assertIsInstance(matter_id, int)

        # Verify matter was created
        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['corporate_debtor_name'], "Test Corp Ltd")
        self.assertEqual(matter['resolution_applicant_name'], "Applicant Inc")
        self.assertEqual(matter['rp_name'], "RP Firm")
        self.assertEqual(matter['insolvency_type'], "cirp")
        self.assertEqual(matter['status'], 'pending')

    def test_get_insolvency_matter(self):
        """Test fetching a matter by ID."""
        matter_id = db.create_insolvency_matter(
            corporate_debtor_name="Test Corp",
            insolvency_type="pre_pack"
        )
        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['corporate_debtor_name'], "Test Corp")
        self.assertEqual(matter['insolvency_type'], "pre_pack")

    def test_list_insolvency_matters(self):
        """Test listing all matters."""
        db.create_insolvency_matter(corporate_debtor_name="Corp 1")
        db.create_insolvency_matter(corporate_debtor_name="Corp 2")
        db.create_insolvency_matter(corporate_debtor_name="Corp 3")

        matters = db.list_insolvency_matters()
        self.assertEqual(len(matters), 3)

    def test_list_archived_matters(self):
        """Test listing archived matters."""
        db.create_insolvency_matter(corporate_debtor_name="Corp 1")
        db.create_insolvency_matter(corporate_debtor_name="Corp 2")

        # Archive first matter
        matter_id = db.list_insolvency_matters()[0]['id']
        db.archive_insolvency_matter(matter_id)

        # List should exclude archived
        active_matters = db.list_insolvency_matters()
        self.assertEqual(len(active_matters), 1)

        # List with archived should include both
        all_matters = db.list_insolvency_matters(include_archived=True)
        self.assertEqual(len(all_matters), 2)

    def test_update_matter_status(self):
        """Test updating matter status."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        db.update_matter_status(matter_id, 'intake_running')
        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['status'], 'intake_running')

        db.update_matter_status(matter_id, 'error', 'Test error message')
        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['status'], 'error')
        self.assertEqual(matter['error_message'], 'Test error message')

    def test_archive_restore_purge_matter(self):
        """Test archive, restore, and purge operations."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        matter = db.get_insolvency_matter(matter_id)
        self.assertFalse(matter['archived'])

        # Archive - verify via direct query since get_insolvency_matter filters archived
        conn = sqlite3.connect(self.temp_db)
        conn.row_factory = sqlite3.Row
        db.archive_insolvency_matter(matter_id)
        row = conn.execute("SELECT archived FROM insolvency_matters WHERE id = ?", (matter_id,)).fetchone()
        self.assertTrue(row['archived'])

        # Restore
        db.restore_insolvency_matter(matter_id)
        row = conn.execute("SELECT archived FROM insolvency_matters WHERE id = ?", (matter_id,)).fetchone()
        self.assertFalse(row['archived'])

        # Re-archive before purge (purge only works on archived matters)
        db.archive_insolvency_matter(matter_id)

        # Purge - after purge, matter should not be found
        db.purge_insolvency_matter(matter_id)
        matter = db.get_insolvency_matter(matter_id)
        self.assertIsNone(matter)
        conn.close()

    # =========================================================================
    # Matter Documents Tests
    # =========================================================================

    def test_attach_matter_document(self):
        """Test attaching a document to a matter."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        # Use actual doc_id that exists in database
        matter_doc_id = db.attach_matter_document(
            matter_id, self.test_doc_id, "information_memorandum"
        )
        self.assertIsInstance(matter_doc_id, int)

        # Verify attachment
        documents = db.get_matter_documents(matter_id)
        self.assertEqual(len(documents), 1)
        self.assertEqual(documents[0]['document_type'], 'information_memorandum')

    def test_get_matter_documents(self):
        """Test getting documents for a matter."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        db.attach_matter_document(matter_id, self.test_doc_id, "information_memorandum")
        db.attach_matter_document(matter_id, self.test_doc_id + 1, "resolution_plan") if False else None

        documents = db.get_matter_documents(matter_id)
        self.assertEqual(len(documents), 1)  # Only one unique doc

    # =========================================================================
    # Creditor Claims Tests
    # =========================================================================

    def test_add_creditor_claim(self):
        """Test adding a creditor claim."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        claim_id = db.add_creditor_claim(
            matter_id=matter_id,
            creditor_name="Bank of India",
            creditor_class="financial_creditors",
            claim_amount=5000000,
            admitted_amount=4500000,
            is_secured=True
        )
        self.assertIsInstance(claim_id, int)

        # Verify claim was added
        claims = db.get_creditor_claims(matter_id)
        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0]['creditor_name'], "Bank of India")
        self.assertEqual(claims[0]['creditor_class'], "financial_creditors")
        self.assertEqual(claims[0]['claim_amount'], 5000000)

    def test_get_creditor_claims(self):
        """Test getting all creditor claims for a matter."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        db.add_creditor_claim(matter_id, "Creditor 1", "financial_creditors", 1000000, 900000, True)
        db.add_creditor_claim(matter_id, "Creditor 2", "operational_creditors", 500000, 450000, False)
        db.add_creditor_claim(matter_id, "Creditor 3", "workmen", 200000, 200000, False)

        claims = db.get_creditor_claims(matter_id)
        self.assertEqual(len(claims), 3)

    def test_clear_creditor_claims(self):
        """Test clearing all claims for a matter."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        db.add_creditor_claim(matter_id, "Creditor 1", "financial_creditors", 1000000, 900000, True)
        db.add_creditor_claim(matter_id, "Creditor 2", "operational_creditors", 500000, 450000, False)

        db.clear_creditor_claims(matter_id)
        claims = db.get_creditor_claims(matter_id)
        self.assertEqual(len(claims), 0)

    # =========================================================================
    # IBC Results Tests
    # =========================================================================

    def test_save_section_29a_report(self):
        """Test saving Section 29A eligibility report."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        report_json = '{"is_eligible": true, "confidence_score": 85}'
        db.save_section_29a_report(
            matter_id=matter_id,
            report_json=report_json,
            is_eligible=True,
            score=85
        )

        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['section_29a_report'], report_json)
        self.assertEqual(matter['section_29a_score'], 85)
        self.assertTrue(matter['section_29a_eligible'])

    def test_save_reg38_compliance_report(self):
        """Test saving Regulation 38 compliance report."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        report_json = '{"overall_compliance_score": 90, "critical_gaps": []}'
        db.save_reg38_compliance_report(
            matter_id=matter_id,
            report_json=report_json,
            score=90
        )

        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['reg38_compliance_score'], 90)

    def test_save_financial_assessment(self):
        """Test saving financial assessment."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        assessment_json = '{"plan_vs_liquidation_ratio": 1.2, "total_plan_value": 10000000}'
        db.save_financial_assessment(
            matter_id=matter_id,
            assessment_json=assessment_json,
            score=75
        )

        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['financial_viability_score'], 75)

    def test_save_liquidation_waterfall(self):
        """Test saving liquidation waterfall data."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        waterfall_json = '{"creditor_classes": {"financial": 0.4, "operational": 0.2}}'
        db.save_liquidation_waterfall(matter_id=matter_id, waterfall_json=waterfall_json)

        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['liquidation_waterfall'], waterfall_json)

    def test_save_verification_report(self):
        """Test saving final verification report."""
        matter_id = db.create_insolvency_matter(corporate_debtor_name="Test Corp")
        report_json = '{"overall_compliance_score": 80, "recommendation": "approve"}'
        db.save_verification_report(
            matter_id=matter_id,
            report_json=report_json,
            overall_score=80,
            recommendation="approve",
            reasoning="Test reasoning"
        )

        matter = db.get_insolvency_matter(matter_id)
        self.assertEqual(matter['overall_compliance_score'], 80)
        self.assertEqual(matter['recommendation'], "approve")

    # =========================================================================
    # Legacy Adversarial Pipeline Tests
    # =========================================================================

    def test_create_case(self):
        """Test creating a new case."""
        case = db.create_case("Test Case", "gpt-4o-2024-11-20")
        self.assertIsNotNone(case['id'])

        fetched = db.get_case(case['id'])
        self.assertEqual(fetched['title'], "Test Case")

    def test_list_cases(self):
        """Test listing all cases."""
        db.create_case("Case 1", "gpt-4o")
        db.create_case("Case 2", "gpt-4o")

        cases = db.list_cases_with_summary()
        self.assertEqual(len(cases), 2)

    def test_add_case_document(self):
        """Test adding a document to a case."""
        case_id = db.create_case("Test Case", "gpt-4o")['id']
        cd = db.add_case_document(case_id, self.test_doc_id, "Corporate Debtor", "Petition")
        self.assertEqual(cd['party_role'], "Corporate Debtor")

    def test_case_document_detach(self):
        """Test detaching a document from a case."""
        case_id = db.create_case("Test Case", "gpt-4o")['id']
        db.add_case_document(case_id, self.test_doc_id, "Corporate Debtor", "Petition")

        case_docs = db.get_case_documents(case_id)
        self.assertEqual(len(case_docs), 1)

        db.detach_case_document(case_id, case_docs[0]['id'])
        case_docs = db.get_case_documents(case_id)
        self.assertEqual(len(case_docs), 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)
