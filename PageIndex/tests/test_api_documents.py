"""
Integration tests for the PageIndex server API - test cases that require document upload.
"""

import os
import sys
import unittest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestServerAPIDocuments(unittest.TestCase):
    """Test server API endpoints with documents."""

    BASE_URL = "http://localhost:8000"
    TEST_PDF_PATH = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'sample_test.pdf'
    )

    @classmethod
    def setUpClass(cls):
        """Test that server is running."""
        try:
            response = requests.get(f"{cls.BASE_URL}/health", timeout=5)
            if response.status_code != 200:
                raise unittest.SkipTest("Server not available")
        except requests.exceptions.ConnectionError:
            raise unittest.SkipTest("Server not available")

        if not os.path.exists(cls.TEST_PDF_PATH):
            raise unittest.SkipTest(f"Test PDF not found at {cls.TEST_PDF_PATH}")

    def test_upload_document(self):
        """Test POST /api/documents/upload"""
        with open(self.TEST_PDF_PATH, 'rb') as f:
            response = requests.post(
                f"{self.BASE_URL}/api/documents/upload",
                files={'pdf': ('test.pdf', f, 'application/pdf')}
            )
        self.assertEqual(response.status_code, 202)
        data = response.json()
        self.assertIn('id', data)
        self.assertEqual(data['status'], 'processing')
        return data['id']

    def test_get_document_status(self):
        """Test GET /api/documents/<id>/status"""
        doc_id = self.test_upload_document()
        response = requests.get(f"{self.BASE_URL}/api/documents/{doc_id}/status")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('status', data)

    def test_get_document(self):
        """Test GET /api/documents/<id>"""
        doc_id = self.test_upload_document()
        response = requests.get(f"{self.BASE_URL}/api/documents/{doc_id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data['id'], doc_id)

    def test_get_document_tree(self):
        """Test GET /api/documents/<id> includes tree after processing"""
        doc_id = self.test_upload_document()

        # Poll until done
        import time
        for _ in range(30):
            response = requests.get(f"{self.BASE_URL}/api/documents/{doc_id}/status")
            data = response.json()
            if data.get('status') == 'done':
                break
            time.sleep(1)

        # Get full document
        response = requests.get(f"{self.BASE_URL}/api/documents/{doc_id}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('tree', data)

    def test_search_documents(self):
        """Test GET /api/search"""
        response = requests.get(f"{self.BASE_URL}/api/search?q=test")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('results', data)

    def test_get_document_text(self):
        """Test GET /api/documents/<id>/text"""
        doc_id = self.test_upload_document()
        response = requests.get(f"{self.BASE_URL}/api/documents/{doc_id}/text")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        # Response has 'blocks' array with nested 'text' field
        self.assertIn('blocks', data)
        self.assertTrue(len(data['blocks']) > 0)
        self.assertIn('text', data['blocks'][0])

    def test_get_folders(self):
        """Test GET /api/folders"""
        response = requests.get(f"{self.BASE_URL}/api/folders")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('folders', data)

    def test_create_folder(self):
        """Test POST /api/folders"""
        response = requests.post(
            f"{self.BASE_URL}/api/folders",
            headers={'Content-Type': 'application/json'},
            json={'name': 'Test Folder'}
        )
        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertEqual(data['name'], 'Test Folder')


if __name__ == '__main__':
    unittest.main(verbosity=2)
