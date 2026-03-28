"""
Grobid Client Integration for Legal Adjudication Domain

This module provides integration with Grobid (https://github.com/grobid/grobid)
for extracting structured data from PDF documents. Grobid uses ML models to parse
PDFs into TEI XML, which we then convert to JSON for schema extraction.

Requirements:
- Grobid server must be running (default: http://localhost:8070)
- Can be started via Docker: docker run -t --rm -p 8070:8070 lfoppiano/grobid:0.8.2

Usage:
    from pageindex.domains.legal_adjudication.grobid_client import GrobidClient

    client = GrobidClient()
    result = client.process_pdf("path/to/document.pdf")
    print(result.json_structure)
"""

import os
import logging
import json
import requests
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime

logger = logging.getLogger(__name__)


@dataclass
class GrobidSection:
    """Represents a section extracted by Grobid."""
    title: Optional[str] = None
    level: int = 0
    start_page: Optional[int] = None
    end_page: Optional[int] = None
    text: str = ""
    subsections: List['GrobidSection'] = field(default_factory=list)


@dataclass
class GrobidCitation:
    """Represents a citation extracted from the document."""
    text: str = ""
    reference_id: Optional[str] = None
    position_in_text: Optional[int] = None


@dataclass
class GrobidDocument:
    """
    Represents the structured output from Grobid.
    This is a simplified version of the CORD-19-like JSON structure.
    """
    document_id: str = ""
    filename: str = ""
    extracted_at: str = ""

    # Bibliographic info
    title: Optional[str] = None
    authors: List[str] = field(default_factory=list)
    publication_date: Optional[str] = None
    doi: Optional[str] = None

    # Structure
    abstract: str = ""
    sections: List[GrobidSection] = field(default_factory=list)

    # Content
    body_text: str = ""
    references: List[GrobidCitation] = field(default_factory=list)

    # Metadata
    page_count: int = 0
    language: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'GrobidDocument':
        """Create from dictionary."""
        return cls(**data)


class GrobidClient:
    """
    Python client for GROBID REST services.

    Provides methods for processing PDF documents and extracting structured data.
    """

    def __init__(
        self,
        server_url: str = None,
        timeout: int = 300,
        max_retries: int = 3
    ):
        """
        Initialize the Grobid client.

        Args:
            server_url: URL of the Grobid server (default: http://localhost:8070)
            timeout: Request timeout in seconds
            max_retries: Maximum number of retry attempts
        """
        self.server_url = server_url or os.getenv("GROBID_URL", "http://localhost:8070")
        self.timeout = timeout
        self.max_retries = max_retries

        # Validate server is reachable
        self._check_server()

    def _check_server(self) -> bool:
        """Check if Grobid server is running and accessible."""
        try:
            response = requests.get(
                f"{self.server_url}/api/isalive",
                timeout=5
            )
            if response.status_code == 200:
                logger.info(f"Grobid server is alive at {self.server_url}")
                return True
        except requests.exceptions.RequestException as e:
            logger.warning(f"Grobid server check failed: {e}")
            return False
        return False

    def process_pdf(
        self,
        pdf_path: str,
        service: str = "processFulltextDocument",
        output_format: str = "json"
    ) -> Optional[GrobidDocument]:
        """
        Process a PDF document through Grobid.

        Args:
            pdf_path: Path to the PDF file
            service: Grobid service to use (processFulltextDocument, processCitation, etc.)
            output_format: Output format ('json', 'tei', 'txt')

        Returns:
            GrobidDocument if successful, None otherwise
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            logger.error(f"PDF file not found: {pdf_path}")
            return None

        url = f"{self.server_url}/api/{service}"

        files = {"input": open(pdf_path, "rb")}

        if output_format == "json":
            files["consolidateCitations"] = (None, "1")
            files["teiCoordinates"] = (None, "persname,figure,table,formula")
            files["generateIDs"] = (None, "true")
            files["includeRawCitations"] = (None, "true")

        for attempt in range(self.max_retries):
            try:
                response = requests.post(
                    url,
                    files=files,
                    timeout=self.timeout,
                    headers={"Accept": "application/json"} if output_format == "json" else {}
                )

                if response.status_code == 200:
                    # Close the file
                    files["input"].close()

                    if output_format == "json":
                        data = response.json()
                        return self._parse_json_output(data, pdf_path.name)
                    else:
                        # Return raw text for TEI/XML
                        return self._parse_text_output(response.text, pdf_path.name)

                elif response.status_code == 503:
                    logger.warning(f"Grobid service unavailable (attempt {attempt + 1}/{self.max_retries})")
                    continue
                else:
                    logger.error(f"Grobid API error: {response.status_code}")
                    break

            except requests.exceptions.RequestException as e:
                logger.error(f"Grobid request error (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    continue
                break

        return None

    def _parse_json_output(self, data: Dict, filename: str) -> GrobidDocument:
        """Parse JSON output from Grobid into GrobidDocument."""
        doc = GrobidDocument(
            filename=filename,
            extracted_at=datetime.now().isoformat()
        )

        # Extract basic metadata
        doc.title = data.get("title", {}).get("text")
        doc.publication_date = data.get("date")

        # Extract authors
        if "authors" in data:
            for author in data["authors"]:
                if "name" in author:
                    doc.authors.append(author["name"])

        # Extract DOI
        if "doi" in data:
            doc.doi = data["doi"]

        # Extract sections
        if "teiHeader" in data and "text" in data["teiHeader"]:
            # Parse sections from TEI structure
            self._parse_sections(data["teiHeader"]["text"], doc)

        # Extract body text
        if "text" in data:
            doc.body_text = data["text"].get("text", "")

        return doc

    def _parse_sections(self, text_data: Dict, doc: GrobidDocument):
        """Parse section structure from Grobid output."""
        # Grobid typically provides sections in a hierarchical structure
        # This is a simplified parser - may need enhancement for complex docs

        if "div" in text_data:
            for section_data in text_data["div"]:
                section = GrobidSection()
                if "head" in section_data:
                    section.title = section_data["head"].get("text")
                if "p" in section_data:
                    section.text = " ".join(p.get("text", "") for p in section_data["p"] if isinstance(p, dict))
                doc.sections.append(section)

    def _parse_text_output(self, text: str, filename: str) -> GrobidDocument:
        """Parse TEI XML or text output into GrobidDocument."""
        doc = GrobidDocument(
            filename=filename,
            extracted_at=datetime.now().isoformat()
        )
        doc.body_text = text[:10000]  # Store first 10k chars
        return doc

    def process_multiple(
        self,
        pdf_paths: List[str],
        batch_size: int = 5
    ) -> List[Optional[GrobidDocument]]:
        """
        Process multiple PDFs concurrently.

        Args:
            pdf_paths: List of PDF file paths
            batch_size: Number of concurrent requests

        Returns:
            List of GrobidDocument objects (None for failures)
        """
        from concurrent.futures import ThreadPoolExecutor, as_completed

        results = []

        with ThreadPoolExecutor(max_workers=batch_size) as executor:
            futures = {
                executor.submit(self.process_pdf, path): path
                for path in pdf_paths
            }

            for future in as_completed(futures):
                try:
                    result = future.result()
                    results.append(result)
                except Exception as e:
                    logger.error(f"Error processing {futures[future]}: {e}")
                    results.append(None)

        return results


def process_pdf_with_grobid(
    pdf_path: str,
    server_url: str = None,
    output_format: str = "json"
) -> Optional[Dict[str, Any]]:
    """
    Convenience function to process a PDF through Grobid.

    Args:
        pdf_path: Path to PDF file
        server_url: Grobid server URL (optional)
        output_format: Output format ('json' or 'tei')

    Returns:
        Dictionary with extracted data, or None on failure
    """
    client = GrobidClient(server_url=server_url)
    result = client.process_pdf(pdf_path, output_format=output_format)

    if result:
        return result.to_dict()
    return None


def main():
    """Command-line interface for Grobid processing."""
    import argparse

    parser = argparse.ArgumentParser(description="Process PDF through Grobid")
    parser.add_argument("pdf_path", help="Path to PDF file")
    parser.add_argument("--server", default=None, help="Grobid server URL")
    parser.add_argument("--format", choices=["json", "tei"], default="json",
                       help="Output format")
    parser.add_argument("--output", help="Output file path")

    args = parser.parse_args()

    result = process_pdf_with_grobid(
        args.pdf_path,
        server_url=args.server,
        output_format=args.format
    )

    if result:
        if args.output:
            with open(args.output, "w") as f:
                json.dump(result, f, indent=2)
            print(f"Output written to {args.output}")
        else:
            print(json.dumps(result, indent=2))
    else:
        print("Failed to process PDF")
        exit(1)


if __name__ == "__main__":
    main()
