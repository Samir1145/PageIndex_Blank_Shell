"""
Indian Kanoon API Integration for Case Verification

This module provides a wrapper around the IKAPI library for verifying
case citations against the Indian Kanoon legal database.

Usage:
    from pageindex.indian_kanoon_client import IndianKanoonClient

    client = IndianKanoonClient()
    result = client.verify_citation("AIR 2023 SC 1234")

    # Or search for cases
    cases = client.search_cases("Section 420 IPC", maxpages=5)
"""

import os
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class VerificationStatus(Enum):
    """Status of case citation verification."""
    VERIFIED = "verified"
    UNVERIFIED = "unverified"
    PARTIAL = "partial"
    ERROR = "error"


@dataclass
class CitationResult:
    """Result of a citation verification check."""
    citation_text: str
    status: VerificationStatus
    docid: Optional[int] = None
    title: Optional[str] = None
    court: Optional[str] = None
    publishdate: Optional[str] = None
    numcites: int = 0
    numcitedby: int = 0
    url: Optional[str] = None
    error_message: Optional[str] = None


class IndianKanoonClient:
    """
    Client for Indian Kanoon API integration.

    Provides methods to:
    - Verify case citations against the database
    - Search for cases by query
    - Fetch document metadata
    - Check if API is configured
    """

    def __init__(self, api_token: Optional[str] = None):
        """
        Initialize the Indian Kanoon client.

        Args:
            api_token: Indian Kanoon API token. If not provided, reads from
                      INDIAN_KANOON_API_KEY environment variable.
        """
        self.api_token = api_token or os.environ.get('INDIAN_KANOON_API_KEY')
        self._ikapi = None
        self._storage = None

        if self.api_token:
            try:
                from .ikapi_wrapper import IKApiWrapper
                self._ikapi = IKApiWrapper(self.api_token)
                logger.info("Indian Kanoon API client initialized successfully")
            except Exception as e:
                logger.warning(f"Failed to initialize IKAPI: {e}")

    def is_configured(self) -> bool:
        """Check if the client has a valid API token."""
        return bool(self.api_token) and self._ikapi is not None

    def verify_citation(self, citation: str) -> CitationResult:
        """
        Verify a case citation against Indian Kanoon database.

        Args:
            citation: The citation text to verify (e.g., "AIR 2023 SC 1234")

        Returns:
            CitationResult with verification status and metadata
        """
        if not self.is_configured():
            logger.warning("Indian Kanoon API not configured - citation will be unverified")
            return CitationResult(
                citation_text=citation,
                status=VerificationStatus.UNVERIFIED,
                error_message="API not configured"
            )

        try:
            # Search for the citation
            results = self._ikapi.search(citation, pagenum=0, maxpages=1)

            if not results or 'docs' not in results or len(results['docs']) == 0:
                return CitationResult(
                    citation_text=citation,
                    status=VerificationStatus.UNVERIFIED,
                    error_message="No matching case found"
                )

            # Get the first matching document
            doc = results['docs'][0]
            docid = doc.get('tid')

            # Fetch detailed metadata
            doc_meta = self._ikapi.fetch_docmeta(docid)

            if doc_meta and 'errmsg' not in doc_meta:
                return CitationResult(
                    citation_text=citation,
                    status=VerificationStatus.VERIFIED,
                    docid=docid,
                    title=doc_meta.get('title', doc.get('title')),
                    court=doc_meta.get('docsource', doc.get('docsource')),
                    publishdate=doc_meta.get('publishdate', doc.get('publishdate')),
                    numcites=doc_meta.get('numcites', 0),
                    numcitedby=doc_meta.get('numcitedby', 0),
                    url=f"https://indiankanoon.org/doc/{docid}/"
                )
            else:
                return CitationResult(
                    citation_text=citation,
                    status=VerificationStatus.PARTIAL,
                    docid=docid,
                    title=doc.get('title'),
                    court=doc.get('docsource'),
                    publishdate=doc.get('publishdate'),
                    url=f"https://indiankanoon.org/doc/{docid}/",
                    error_message="Metadata fetch failed"
                )

        except Exception as e:
            logger.error(f"Error verifying citation '{citation}': {e}")
            return CitationResult(
                citation_text=citation,
                status=VerificationStatus.ERROR,
                error_message=str(e)
            )

    def verify_citations(self, citations: List[str]) -> List[CitationResult]:
        """
        Verify multiple citations in batch.

        Args:
            citations: List of citation strings to verify

        Returns:
            List of CitationResult objects
        """
        return [self.verify_citation(c) for c in citations]

    def search_cases(self, query: str, maxpages: int = 5) -> List[Dict[str, Any]]:
        """
        Search for cases by query.

        Args:
            query: Search query (e.g., "Section 420 IPC")
            maxpages: Maximum number of result pages to fetch

        Returns:
            List of case documents matching the query
        """
        if not self.is_configured():
            logger.warning("Indian Kanoon API not configured - cannot search")
            return []

        try:
            all_docs = []
            pagenum = 0

            while pagenum < maxpages:
                results = self._ikapi.search(query, pagenum=pagenum, maxpages=1)

                if not results or 'docs' not in results:
                    break

                docs = results['docs']
                if len(docs) == 0:
                    break

                all_docs.extend(docs)
                pagenum += 1

            return all_docs

        except Exception as e:
            logger.error(f"Error searching cases for query '{query}': {e}")
            return []

    def fetch_case_details(self, docid: int) -> Optional[Dict[str, Any]]:
        """
        Fetch detailed information about a specific case.

        Args:
            docid: Indian Kanoon document ID

        Returns:
            Case metadata dictionary or None if not found
        """
        if not self.is_configured():
            return None

        try:
            return self._ikapi.fetch_docmeta(docid)
        except Exception as e:
            logger.error(f"Error fetching case details for docid {docid}: {e}")
            return None


# Singleton instance for application-wide use
_client_instance: Optional[IndianKanoonClient] = None


def get_ik_client() -> IndianKanoonClient:
    """Get or create the singleton Indian Kanoon client instance."""
    global _client_instance
    if _client_instance is None:
        _client_instance = IndianKanoonClient()
    return _client_instance


def verify_citation(citation: str) -> CitationResult:
    """
    Convenience function to verify a single citation.
    Uses the singleton client instance.
    """
    return get_ik_client().verify_citation(citation)


def verify_citations(citations: List[str]) -> List[CitationResult]:
    """
    Convenience function to verify multiple citations.
    Uses the singleton client instance.
    """
    return get_ik_client().verify_citations(citations)
