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
    print(result.to_dict())
"""

import os
import logging
import json
import requests
import xml.etree.ElementTree as ET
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
    raw_tei_xml: str = ""  # Raw TEI XML string returned by Grobid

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
        output_format: str = "tei"
    ) -> Optional[GrobidDocument]:
        """
        Process a PDF document through Grobid.

        Args:
            pdf_path: Path to the PDF file
            service: Grobid service to use (processFulltextDocument, processCitation, etc.)
            output_format: Output format ('tei', 'txt'). Note: Grobid returns XML by default.

        Returns:
            GrobidDocument if successful, None otherwise
        """
        pdf_path = Path(pdf_path)
        if not pdf_path.exists():
            logger.error(f"PDF file not found: {pdf_path}")
            return None

        url = f"{self.server_url}/api/{service}"

        for attempt in range(self.max_retries):
            try:
                files = {"input": open(pdf_path, "rb")}
                # Request coordinate generation for key elements (sections, sentences, figures)
                form_data = {
                    "teiCoordinates": ["head", "s", "ref", "figure", "formula"],
                    "generateIDs": "1",
                }
                response = requests.post(
                    url,
                    files=files,
                    data=form_data,
                    timeout=self.timeout,
                    headers={"Accept": "application/xml"} if output_format == "tei" else {"Accept": "text/plain"}
                )

                if response.status_code == 200:
                    files["input"].close()

                    if not response.text or not response.text.strip():
                        logger.warning(f"Grobid returned empty body for {pdf_path.name} (attempt {attempt + 1})")
                        continue

                    if output_format == "tei":
                        return self._parse_tei_xml(response.text, pdf_path.name)
                    else:
                        return self._parse_text_output(response.text, pdf_path.name)

                elif response.status_code == 503:
                    logger.warning(f"Grobid service unavailable (attempt {attempt + 1}/{self.max_retries})")
                    continue
                elif response.status_code == 406:
                    logger.error(f"Grobid: Not Acceptable - check Accept header for {service}")
                    break
                else:
                    logger.error(f"Grobid API error: {response.status_code}")
                    logger.error(f"Response: {response.text[:200]}")
                    break

            except requests.exceptions.RequestException as e:
                logger.error(f"Grobid request error (attempt {attempt + 1}): {e}")
                if attempt < self.max_retries - 1:
                    continue
                break

        return None

    def _parse_tei_xml(self, xml_text: str, filename: str) -> GrobidDocument:
        """Parse TEI XML output from Grobid into GrobidDocument."""
        doc = GrobidDocument(
            filename=filename,
            extracted_at=datetime.now().isoformat(),
            raw_tei_xml=xml_text,
        )

        try:
            root = ET.fromstring(xml_text)

            # Define namespace
            ns = {'tei': 'http://www.tei-c.org/ns/1.0'}

            # Extract title
            title_elem = root.find('.//tei:title[@level="a"]', ns)
            if title_elem is not None and title_elem.text:
                doc.title = title_elem.text.strip()

            # Extract publication date
            date_elem = root.find('.//tei:date[@type="published"]', ns)
            if date_elem is not None and date_elem.text:
                doc.publication_date = date_elem.text.strip()

            # Extract abstract
            abstract_elem = root.find('.//tei:abstract', ns)
            if abstract_elem is not None:
                abstract_text = ET.tostring(abstract_elem, encoding='unicode', method='text')
                doc.abstract = abstract_text.strip()[:500]

            # Extract body text
            body = root.find('.//tei:text//tei:body', ns)
            if body is not None:
                # Flatten all text from body
                doc.body_text = ' '.join(text.strip() for text in body.itertext() if text.strip())[:10000]

            # Extract sections from body divs
            self._parse_sections_from_xml(body, doc, ns, level=0)

            # Extract references
            bibl_struct = root.find('.//tei:back//tei:biblStruct', ns)
            if bibl_struct is not None:
                ref_elem = bibl_struct.find('.//tei:title', ns)
                if ref_elem is not None and ref_elem.text:
                    citation = GrobidCitation()
                    citation.text = ref_elem.text
                    doc.references.append(citation)

        except ET.ParseError as e:
            logger.error(f"XML parsing error: {e}")
            # Fallback: store raw text
            doc.body_text = xml_text[:10000]

        return doc

    def _parse_sections_from_xml(self, body: ET.Element, doc: GrobidDocument, ns: Dict, level: int):
        """Parse section structure from XML body element."""
        if body is None:
            return

        for div in body.findall('tei:div', ns):
            head = div.find('tei:head', ns)
            section = GrobidSection()
            section.level = level

            if head is not None and head.text:
                section.title = head.text.strip()

            # Get text content of this div
            paragraphs = div.findall('tei:p', ns)
            if paragraphs:
                section.text = ' '.join(p.text.strip() for p in paragraphs if p.text)

            if section.title or section.text:
                doc.sections.append(section)

            # Recurse into subsections
            self._parse_sections_from_xml(div, doc, ns, level + 1)

    def _parse_sections(self, text_data: Dict, doc: GrobidDocument):
        """Parse section structure from Grobid JSON output (legacy)."""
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
        """Parse plain text output into GrobidDocument."""
        doc = GrobidDocument(
            filename=filename,
            extracted_at=datetime.now().isoformat()
        )
        doc.body_text = text[:10000]  # Store first 10k chars
        return doc

    def process_pdf_with_json(self, pdf_path: str) -> Optional[Dict[str, Any]]:
        """
        Process a PDF through Grobid and return a simplified JSON structure.
        Uses Grobid's JSON endpoint if available, otherwise parses TEI XML.
        """
        # Grobid 0.8.2 doesn't have a native JSON endpoint
        # We process as TEI and convert to simplified JSON
        result = self.process_pdf(pdf_path, output_format="tei")
        if result:
            return {
                "title": result.title,
                "authors": result.authors,
                "publication_date": result.publication_date,
                "abstract": result.abstract,
                "sections": [
                    {
                        "title": s.title,
                        "level": s.level,
                        "text": s.text[:200]
                    }
                    for s in result.sections[:10]
                ],
                "body_text": result.body_text[:1000],
                "page_count": result.page_count
            }
        return None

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
    output_format: str = "tei"
) -> Optional[Dict[str, Any]]:
    """
    Convenience function to process a PDF through Grobid.

    Args:
        pdf_path: Path to PDF file
        server_url: Grobid server URL (optional)
        output_format: Output format ('tei', 'json')

    Returns:
        Dictionary with extracted data, or None on failure
    """
    client = GrobidClient(server_url=server_url)
    result = client.process_pdf(pdf_path, output_format=output_format)

    if result:
        if output_format == "json":
            return client.process_pdf_with_json(pdf_path)
        return result.to_dict()
    return None


def main():
    """Command-line interface for Grobid processing."""
    import argparse

    parser = argparse.ArgumentParser(description="Process PDF through Grobid")
    parser.add_argument("pdf_path", help="Path to PDF file")
    parser.add_argument("--server", default=None, help="Grobid server URL")
    parser.add_argument("--format", choices=["tei", "json"], default="tei",
                       help="Output format (TEI XML or simplified JSON)")
    parser.add_argument("--output", help="Output file path")

    args = parser.parse_args()

    client = GrobidClient(server_url=args.server)
    result = client.process_pdf(args.pdf_path, output_format=args.format)

    if result:
        if args.output:
            with open(args.output, "w") as f:
                if args.format == "json":
                    # Convert to simplified JSON
                    output_data = {
                        "title": result.title,
                        "authors": result.authors,
                        "publication_date": result.publication_date,
                        "sections": [
                            {"title": s.title, "level": s.level}
                            for s in result.sections[:20]
                        ],
                        "page_count": result.page_count
                    }
                    json.dump(output_data, f, indent=2)
                else:
                    f.write(result.body_text)
            print(f"Output written to {args.output}")
        else:
            if args.format == "json":
                output_data = {
                    "title": result.title,
                    "authors": result.authors,
                    "publication_date": result.publication_date,
                    "sections": [
                        {"title": s.title, "level": s.level}
                        for s in result.sections[:20]
                    ],
                    "page_count": result.page_count
                }
                print(json.dumps(output_data, indent=2))
            else:
                print(result.body_text[:2000])
    else:
        print("Failed to process PDF")
        exit(1)


def parse_grobid_sections(xml_text: str) -> List[Dict[str, Any]]:
    """
    Parse GROBID TEI XML and extract document sections with coordinates.

    Returns a list of sections, each with:
        - title: section heading (str)
        - body_text: paragraph text (str, max 2000 chars)
        - page: page number (int, 0 if unknown)
        - x, y, w, h: bounding box in PDF points (float)
        - level: nesting depth (int, 0 = top-level)
    """
    sections = []

    def _parse_coords_first(coords_str):
        """Return first {page,x,y,w,h} from 'page,x,y,w,h;...' string, or None."""
        if not coords_str:
            return None
        for segment in coords_str.split(';'):
            parts = segment.strip().split(',')
            if len(parts) == 5:
                try:
                    page, x, y, w, h = map(float, parts)
                    return {'page': int(page), 'x': x, 'y': y, 'w': w, 'h': h}
                except (ValueError, TypeError):
                    continue
        return None

    def _elem_text(elem):
        return ' '.join(t.strip() for t in elem.itertext() if t.strip())

    def _process_div(div, ns, level):
        head = div.find('tei:head', ns)
        title = head.text.strip() if (head is not None and head.text) else ''

        # Prefer coords on the div itself; fall back to head
        coords = _parse_coords_first(div.get('coords', ''))
        if coords is None and head is not None:
            coords = _parse_coords_first(head.get('coords', ''))

        # Collect paragraph text (direct children only, not nested divs)
        paras = []
        for p in div.findall('tei:p', ns):
            t = _elem_text(p)
            if t:
                paras.append(t)
        body_text = ' '.join(paras)[:2000]

        if coords:
            sections.append({
                'title': title or f'Section (p.{coords["page"]})',
                'body_text': body_text,
                'page': coords['page'],
                'x': coords['x'],
                'y': coords['y'],
                'w': coords['w'],
                'h': coords['h'],
                'level': level,
            })
        elif title or body_text:
            sections.append({
                'title': title or 'Untitled Section',
                'body_text': body_text,
                'page': 0,
                'x': 0.0, 'y': 0.0, 'w': 0.0, 'h': 0.0,
                'level': level,
            })

        # Recurse into nested divs
        for subdiv in div.findall('tei:div', ns):
            _process_div(subdiv, ns, level + 1)

    try:
        root = ET.fromstring(xml_text)
        ns = {'tei': 'http://www.tei-c.org/ns/1.0'}
        body = root.find('.//tei:text//tei:body', ns)
        if body is not None:
            for div in body.findall('tei:div', ns):
                _process_div(div, ns, 0)
    except ET.ParseError as e:
        logger.error(f"XML parsing error in parse_grobid_sections: {e}")

    return sections


def parse_grobid_annotations_with_coords(xml_text: str) -> List[Dict[str, Any]]:
    """
    Parse GROBID TEI XML and extract annotations with coordinates.

    Returns a list of annotations with type, text, and coordinates.
    Each annotation has:
        - type: 'title', 'abstract', 'section', 'citation', 'figure', 'formula', 'footnote'
        - text: extracted text content
        - coords: list of coordinate objects with {page, x, y, w, h}
    """
    annotations = []

    try:
        root = ET.fromstring(xml_text)
        ns = {'tei': 'http://www.tei-c.org/ns/1.0'}

        def parse_coords(coords_str: str) -> List[Dict[str, Any]]:
            """Parse coordinate string like 'page,x,y,w,h;page,x,y,w,h'"""
            if not coords_str:
                return []
            result = []
            for segment in coords_str.split(';'):
                parts = segment.strip().split(',')
                if len(parts) == 5:
                    try:
                        page, x, y, w, h = map(float, parts)
                        result.append({
                            'page': int(page),
                            'x': x,
                            'y': y,
                            'w': w,
                            'h': h
                        })
                    except (ValueError, TypeError):
                        continue
            return result

        def add_annotation(type: str, text: str, coords_list: List[Dict[str, Any]]):
            """Add annotation if it has coordinates."""
            if coords_list:
                for coord in coords_list:
                    annotations.append({
                        'type': type,
                        'text': text.strip()[:200] if text else '',
                        'page': coord['page'],
                        'x': coord['x'],
                        'y': coord['y'],
                        'w': coord['w'],
                        'h': coord['h']
                    })

        # Title
        title_elem = root.find('.//tei:title[@level="a"]', ns)
        if title_elem is not None:
            coords = parse_coords(title_elem.get('coords', ''))
            add_annotation('title', title_elem.text, coords)

        # Abstract sentences (or whole abstract)
        abstract = root.find('.//tei:abstract', ns)
        if abstract is not None:
            abs_sents = abstract.findall('.//tei:s[@coords]', ns)
            if abs_sents:
                for sent in abs_sents:
                    coords = parse_coords(sent.get('coords', ''))
                    add_annotation('abstract', sent.text, coords)
            else:
                coords = parse_coords(abstract.get('coords', ''))
                add_annotation('abstract', abstract.text, coords)

        # Section headings
        for head in root.findall('.//tei:body//tei:div/tei:head[@coords]', ns):
            coords = parse_coords(head.get('coords', ''))
            add_annotation('section', head.text, coords)

        # Inline citations
        for ref in root.findall('.//tei:ref[@type="bibr"][@coords]', ns):
            coords = parse_coords(ref.get('coords', ''))
            text = ref.text or '[ref]'
            add_annotation('citation', text, coords)

        # Figures / tables
        for fig in root.findall('.//tei:figure[@coords]', ns):
            coords = parse_coords(fig.get('coords', ''))
            head = fig.find('.//tei:head', ns)
            fig_desc = fig.find('.//tei:figDesc', ns)
            label = (
                head.text if head is not None else None
            ) or (fig_desc.text[:80] if fig_desc is not None else None) or (
                'Table' if fig.get('type') == 'table' else 'Figure'
            )
            add_annotation('figure', label, coords)

        # Formulas
        for formula in root.findall('.//tei:formula[@coords]', ns):
            coords = parse_coords(formula.get('coords', ''))
            label = (
                formula.get('xml:id') or
                formula.get('{http://www.w3.org/XML/1998/namespace}id') or
                'Formula'
            )
            add_annotation('formula', label, coords)

        # Footnotes
        for note in root.findall('.//tei:note[@place="foot"][@coords]', ns):
            coords = parse_coords(note.get('coords', ''))
            add_annotation('footnote', note.text, coords)

    except ET.ParseError as e:
        logger.error(f"XML parsing error: {e}")

    return annotations


if __name__ == "__main__":
    main()
