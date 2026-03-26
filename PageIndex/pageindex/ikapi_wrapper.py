"""
Wrapper for IKAPI library to integrate with the Indian Kanoon client.

This module adapts the IKAPI library from the IKAPI folder to work
with our IndianKanoonClient interface.
"""

import sys
import os
from typing import Optional, Dict, Any
import json
import logging

logger = logging.getLogger(__name__)


class IKApiWrapper:
    """
    Thin wrapper around the IKAPI library's IKApi class.
    Provides a simpler interface for our use case.
    """

    def __init__(self, api_token: str):
        """
        Initialize the IKAPI wrapper.

        Args:
            api_token: Indian Kanoon API authentication token
        """
        self.api_token = api_token
        self._ikapi = None
        self._storage = None

        # Add IKAPI python folder to path
        ikapi_path = os.path.join(os.path.dirname(__file__), '..', '..', 'IKAPI', 'python')
        if ikapi_path not in sys.path:
            sys.path.insert(0, ikapi_path)

        try:
            # Import the IKAPI module
            import ikapi

            # Create a minimal args object that IKApi expects
            class Args:
                def __init__(self, token):
                    self.token = token
                    self.maxcites = 0
                    self.maxcitedby = 0
                    self.orig = False
                    self.maxpages = 10
                    self.pathbysrc = False
                    self.numworkers = 1
                    self.addedtoday = False
                    self.fromdate = None
                    self.todate = None
                    self.sortby = None
                    self.csv_output = False
                    self.docs_count = False

            args = Args(api_token)

            # Create a minimal storage object
            class MinimalStorage:
                def exists(self, path):
                    return False
                def exists_original(self, path):
                    return []
                def save_json(self, data, path):
                    pass
                def save_original(self, data, path):
                    return True
                def get_json_orig_path(self, docpath, docid):
                    return (f"{docpath}/{docid}.json", f"{docpath}/{docid}_original")
                def get_docpath(self, docsource, publishdate):
                    return "/tmp"
                def get_search_path(self, q):
                    return "/tmp"
                def get_tocwriter(self, datadir):
                    return (None, None)
                def get_docpath_by_position(self, datadir, current):
                    return "/tmp"
                def get_json_path(self, q):
                    return f"/tmp/{q}.json"

            self._storage = MinimalStorage()
            self._ikapi = ikapi.IKApi(args, self._storage)
            logger.info("IKAPI wrapper initialized successfully")

        except ImportError as e:
            logger.error(f"Failed to import IKAPI module: {e}")
            raise
        except Exception as e:
            logger.error(f"Failed to initialize IKAPI: {e}")
            raise

    def call_api(self, url: str) -> Optional[str]:
        """
        Make an API call to Indian Kanoon.

        Args:
            url: API endpoint URL path

        Returns:
            JSON response string or None on error
        """
        if not self._ikapi:
            return None
        return self._ikapi.call_api(url)

    def fetch_doc(self, docid: int) -> Optional[str]:
        """
        Fetch document content by ID.

        Args:
            docid: Indian Kanoon document ID

        Returns:
            JSON document content as string
        """
        if not self._ikapi:
            return None
        return self._ikapi.fetch_doc(docid)

    def fetch_docmeta(self, docid: int) -> Optional[Dict[str, Any]]:
        """
        Fetch document metadata.

        Args:
            docid: Indian Kanoon document ID

        Returns:
            Dictionary with document metadata
        """
        if not self._ikapi:
            return None

        try:
            result = self._ikapi.fetch_docmeta(docid)
            if result:
                return json.loads(result)
            return None
        except json.JSONDecodeError:
            logger.error(f"Failed to parse JSON for docid {docid}")
            return None

    def search(self, query: str, pagenum: int = 0, maxpages: int = 1) -> Optional[Dict[str, Any]]:
        """
        Search for documents.

        Args:
            query: Search query string
            pagenum: Page number (0-indexed)
            maxpages: Maximum pages to return

        Returns:
            Dictionary with search results including 'docs' list
        """
        if not self._ikapi:
            return None

        try:
            result = self._ikapi.search(query, pagenum, maxpages)
            if result:
                return json.loads(result)
            return None
        except json.JSONDecodeError:
            logger.error(f"Failed to parse search results for query '{query}'")
            return None

    def fetch_orig_doc(self, docid: int) -> Optional[str]:
        """
        Fetch original document (base64 encoded).

        Args:
            docid: Indian Kanoon document ID

        Returns:
            Base64 encoded document content
        """
        if not self._ikapi:
            return None
        return self._ikapi.fetch_orig_doc(docid)

    def fetch_doc_fragment(self, docid: int, query: str) -> Optional[Dict[str, Any]]:
        """
        Fetch a fragment of a document matching a query.

        Args:
            docid: Indian Kanoon document ID
            query: Search query within the document

        Returns:
            Dictionary with document fragment
        """
        if not self._ikapi:
            return None

        try:
            result = self._ikapi.fetch_doc_fragment(docid, query)
            if result:
                return json.loads(result)
            return None
        except json.JSONDecodeError:
            logger.error(f"Failed to parse doc fragment for docid {docid}")
            return None
