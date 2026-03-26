"""
Integration tests for the PageIndex server API.
Tests all IBC and legacy adversarial pipeline API endpoints.
"""

import os
import sys
import json
import unittest
import requests

# Add parent directory to path and import db
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import db


class TestServerAPI(unittest.TestCase):
    """Test server API endpoints."""

    BASE_URL = "http://localhost:8000"

    @classmethod
    def setUpClass(cls):
        """Test that server is running."""
        try:
            response = requests.get(f"{cls.BASE_URL}/health", timeout=5)
            if response.status_code != 200:
                raise unittest.SkipTest("Server not available")
        except requests.exceptions.ConnectionError:
            raise unittest.SkipTest("Server not available")

    # =========================================================================
    # IBC Matters API Tests
    # =========================================================================

    def test_list_insolvency_matters(self):
        """Test GET /api/insolvency/matters"""
        response = requests.get(f"{self.BASE_URL}/api/insolvency/matters")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('matters', data)

    def test_create_insolvency_matter(self):
        """Test POST /api/insolvency/matters"""
        response = requests.post(
            f"{self.BASE_URL}/api/insolvency/matters",
            headers={'Content-Type': 'application/json'},
            json={
                'corporate_debtor_name': 'Test Corp Ltd',
                'resolution_applicant_name': 'Applicant Inc',
                'rp_name': 'RP Firm',
                'insolvency_type': 'cirp'
            }
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['corporate_debtor_name'], 'Test Corp Ltd')
        self.assertEqual(data['insolvency_type'], 'cirp')
        return data['id']

    def test_get_insolvency_matter(self):
        """Test GET /api/insolvency/matters/<id>"""
        matter_id = self.test_create_insolvency_matter()
        response = requests.get(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['matter']['corporate_debtor_name'], 'Test Corp Ltd')

    def test_update_matter_document(self):
        """Test POST /api/insolvency/matters/<id>/documents"""
        matter_id = self.test_create_insolvency_matter()
        # First create a document to attach
        import os
        test_pdf = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_test.pdf')
        if os.path.exists(test_pdf):
            with open(test_pdf, 'rb') as f:
                resp = requests.post(
                    f"{self.BASE_URL}/api/documents/upload",
                    files={'pdf': ('test.pdf', f, 'application/pdf')}
                )
                doc_id = resp.json()['id']
        else:
            # If no test file, we'll test with whatever doc exists
            resp = requests.get(f"{self.BASE_URL}/api/documents")
            docs = resp.json().get('documents', [])
            if docs:
                doc_id = docs[0]['id']
            else:
                self.skipTest("No document available to attach")

        response = requests.post(
            f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/documents",
            headers={'Content-Type': 'application/json'},
            json={
                'doc_id': doc_id,
                'document_type': 'information_memorandum'
            }
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['document_type'], 'information_memorandum')

    def test_add_creditor_claim(self):
        """Test POST /api/insolvency/matters/<id>/creditor_claims"""
        matter_id = self.test_create_insolvency_matter()
        response = requests.post(
            f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/creditor_claims",
            headers={'Content-Type': 'application/json'},
            json={
                'creditor_name': 'Bank of India',
                'creditor_class': 'financial_creditors',
                'claim_amount': 5000000,
                'admitted_amount': 4500000,
                'is_secured': True
            }
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertIn('id', data)

    def test_get_creditor_claims(self):
        """Test GET /api/insolvency/matters/<id>/creditor_claims"""
        matter_id = self.test_create_insolvency_matter()
        # Add a claim first
        requests.post(
            f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/creditor_claims",
            headers={'Content-Type': 'application/json'},
            json={
                'creditor_name': 'Bank of India',
                'creditor_class': 'financial_creditors',
                'claim_amount': 5000000
            }
        )
        # Get claims
        response = requests.get(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/creditor_claims")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('creditor_claims', data)
        self.assertGreater(len(data['creditor_claims']), 0)

    def test_clear_creditor_claims(self):
        """Test POST /api/insolvency/matters/<id>/creditor_claims/clear"""
        matter_id = self.test_create_insolvency_matter()
        # Add claims
        requests.post(
            f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/creditor_claims",
            headers={'Content-Type': 'application/json'},
            json={'creditor_name': 'Creditor 1', 'creditor_class': 'financial', 'claim_amount': 1000000}
        )
        # Clear claims
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/creditor_claims/clear")
        self.assertEqual(response.status_code, 200)

    def test_delete_creditor_claim(self):
        """Test DELETE /api/insolvency/matters/<id>/creditor_claims/<claim_id>"""
        matter_id = self.test_create_insolvency_matter()
        # Add a claim
        resp = requests.post(
            f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/creditor_claims",
            headers={'Content-Type': 'application/json'},
            json={'creditor_name': 'Creditor 1', 'creditor_class': 'financial', 'claim_amount': 1000000}
        )
        claim_id = resp.json()['id']
        # Delete claim
        response = requests.delete(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/creditor_claims/{claim_id}")
        self.assertEqual(response.status_code, 200)

    def test_get_insolvency_report(self):
        """Test GET /api/insolvency/matters/<id>/report"""
        matter_id = self.test_create_insolvency_matter()
        response = requests.get(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/report")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['matter_id'], matter_id)

    def test_reset_insolvency_matter(self):
        """Test POST /api/insolvency/matters/<id>/reset"""
        # First create and set to error state
        matter_id = self.test_create_insolvency_matter()
        db.update_matter_status(matter_id, 'error', 'Test error')
        # Reset
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/reset")
        self.assertEqual(response.status_code, 200)

    def test_archive_restore_purge_matter(self):
        """Test archive, restore, and purge operations."""
        matter_id = self.test_create_insolvency_matter()

        # Archive
        response = requests.delete(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}")
        self.assertEqual(response.status_code, 200)

        # Restore
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/restore")
        self.assertEqual(response.status_code, 200)

        # Re-archive before purge (purge only works on archived matters)
        response = requests.delete(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}")
        self.assertEqual(response.status_code, 200)

        # Purge
        response = requests.delete(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/purge")
        self.assertEqual(response.status_code, 200)

    # =========================================================================
    # IBC Pipeline Stage Tests
    # =========================================================================

    def test_run_intake_stage(self):
        """Test POST /api/insolvency/matters/<id>/run/intake"""
        matter_id = self.test_create_insolvency_matter()
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/run/intake")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'intake_running')

    def test_run_eligibility_stage(self):
        """Test POST /api/insolvency/matters/<id>/run/eligibility"""
        matter_id = self.test_create_insolvency_matter()
        db.update_matter_status(matter_id, 'intake_done')
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/run/eligibility")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'eligibility_running')

    def test_run_compliance_stage(self):
        """Test POST /api/insolvency/matters/<id>/run/compliance"""
        matter_id = self.test_create_insolvency_matter()
        db.update_matter_status(matter_id, 'eligibility_done')
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/run/compliance")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'compliance_running')

    def test_run_financial_stage(self):
        """Test POST /api/insolvency/matters/<id>/run/financial"""
        matter_id = self.test_create_insolvency_matter()
        db.update_matter_status(matter_id, 'compliance_done')
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/run/financial")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'financial_running')

    def test_run_final_report_stage(self):
        """Test POST /api/insolvency/matters/<id>/run/final_report"""
        matter_id = self.test_create_insolvency_matter()
        db.update_matter_status(matter_id, 'financial_done')
        response = requests.post(f"{self.BASE_URL}/api/insolvency/matters/{matter_id}/run/final_report")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['status'], 'report_running')

    # =========================================================================
    # Legacy Adversarial Pipeline Tests
    # =========================================================================

    def test_list_cases(self):
        """Test GET /api/cases"""
        response = requests.get(f"{self.BASE_URL}/api/cases")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('cases', data)

    def test_create_case(self):
        """Test POST /api/cases"""
        response = requests.post(
            f"{self.BASE_URL}/api/cases",
            headers={'Content-Type': 'application/json'},
            json={'title': 'Test Case', 'model': 'gpt-4o-2024-11-20'}
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['title'], 'Test Case')

    def test_get_case(self):
        """Test GET /api/cases/<id>"""
        response = requests.post(
            f"{self.BASE_URL}/api/cases",
            headers={'Content-Type': 'application/json'},
            json={'title': 'Test Case', 'model': 'gpt-4o-2024-11-20'}
        )
        case_id = response.json()['id']
        response = requests.get(f"{self.BASE_URL}/api/cases/{case_id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['case']['title'], 'Test Case')

    def test_add_case_document(self):
        """Test POST /api/cases/<id>/documents"""
        response = requests.post(
            f"{self.BASE_URL}/api/cases",
            headers={'Content-Type': 'application/json'},
            json={'title': 'Test Case', 'model': 'gpt-4o-2024-11-20'}
        )
        case_id = response.json()['id']
        # Get first available document
        resp = requests.get(f"{self.BASE_URL}/api/documents")
        docs = resp.json().get('documents', [])
        if docs:
            doc_id = docs[0]['id']
        else:
            self.skipTest("No document available to attach")
            return

        response = requests.post(
            f"{self.BASE_URL}/api/cases/{case_id}/documents",
            headers={'Content-Type': 'application/json'},
            json={'doc_id': doc_id, 'party_role': 'Corporate Debtor', 'document_type': 'Petition'}
        )
        self.assertEqual(response.status_code, 201)

    def test_update_party_names(self):
        """Test PATCH /api/cases/<id>/party-names"""
        response = requests.post(
            f"{self.BASE_URL}/api/cases",
            headers={'Content-Type': 'application/json'},
            json={'title': 'Test Case', 'model': 'gpt-4o-2024-11-20'}
        )
        case_id = response.json()['id']
        response = requests.patch(
            f"{self.BASE_URL}/api/cases/{case_id}/party-names",
            headers={'Content-Type': 'application/json'},
            json={'role': 'Corporate Debtor', 'name': 'Test Corporate Debtor'}
        )
        self.assertEqual(response.status_code, 200)


if __name__ == '__main__':
    unittest.main(verbosity=2)
