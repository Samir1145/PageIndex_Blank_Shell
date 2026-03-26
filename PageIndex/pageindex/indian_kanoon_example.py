"""
Example: Integrating Indian Kanoon API with the Adversarial Pipeline

This example shows how to use the Indian Kanoon client within the
pipeline agents to verify case citations.

Usage in pipeline agents:
    from pageindex.indian_kanoon_client import verify_citations

    # In the Registrar or Judge agent:
    citations = extract_citations_from_text(submission_text)
    verification_results = verify_citations(citations)

    # Use results in prompts:
    verified_cases = [r for r in verification_results if r.status.value == 'verified']
    unverified_cases = [r for r in verification_results if r.status.value == 'unverified']
"""

from typing import List, Dict, Any
import re


def extract_citations_from_text(text: str) -> List[str]:
    """
    Extract potential case citations from text.

    This is a simple regex-based extractor. For production use,
    consider using a more sophisticated NLP approach.

    Args:
        text: Text to extract citations from

    Returns:
        List of citation strings
    """
    # Common Indian citation patterns
    patterns = [
        # AIR patterns: AIR 2023 SC 1234, AIR 2022 Del 567
        r'AIR\s+\d{4}\s+[A-Za-z]+\s+\d+',
        # SCC patterns: (2023) 4 SCC 123
        r'\(\d{4}\)\s+\d+\s+SCC\s+\d+',
        # SCR patterns: (2023) 1 SCR 456
        r'\(\d{4}\)\s+\d+\s+SCR\s+\d+',
        # Scale patterns: 2023 (4) SCALE 123
        r'\d{4}\s+\(\d+\)\s+SCALE\s+\d+',
        # LLJ patterns: 2023 LLJ 1234
        r'\d{4}\s+LLJ\s+\d+',
    ]

    citations = []
    for pattern in patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        citations.extend(matches)

    # Remove duplicates while preserving order
    seen = set()
    unique_citations = []
    for c in citations:
        normalized = c.lower().strip()
        if normalized not in seen:
            seen.add(normalized)
            unique_citations.append(c)

    return unique_citations


def format_citation_verification_for_prompt(verification_results: List[Any]) -> str:
    """
    Format citation verification results for inclusion in LLM prompts.

    Args:
        verification_results: List of CitationResult objects

    Returns:
        Formatted string for prompt
    """
    if not verification_results:
        return "No citations found in submission."

    lines = ["## Citation Verification Report\\n"]

    verified = [r for r in verification_results if r.status.value == 'verified']
    partial = [r for r in verification_results if r.status.value == 'partial']
    unverified = [r for r in verification_results if r.status.value == 'unverified']
    errors = [r for r in verification_results if r.status.value == 'error']

    if verified:
        lines.append("### Verified Citations (Found in Indian Kanoon Database)\\n")
        for r in verified:
            lines.append(f"- **{r.citation_text}**")
            lines.append(f"  - Title: {r.title or 'N/A'}")
            lines.append(f"  - Court: {r.court or 'N/A'}")
            lines.append(f"  - Date: {r.publishdate or 'N/A'}")
            lines.append(f"  - URL: {r.url or 'N/A'}")
            lines.append("")

    if partial:
        lines.append("\\n### Partially Verified Citations\\n")
        for r in partial:
            lines.append(f"- **{r.citation_text}** - Found but metadata incomplete")

    if unverified:
        lines.append("\\n### Unverified Citations (Not Found in Database)\\n")
        for r in unverified:
            lines.append(f"- **{r.citation_text}**")

    if errors:
        lines.append("\\n### Citations with Verification Errors\\n")
        for r in errors:
            lines.append(f"- **{r.citation_text}** - Error: {r.error_message}")

    return "\\n".join(lines)


# Example integration function for use in agents
def verify_submission_citations(submission_text: str) -> Dict[str, Any]:
    """
    Full pipeline for extracting and verifying citations from a submission.

    Args:
        submission_text: The text of the party submission

    Returns:
        Dictionary with:
            - citations: List of extracted citation strings
            - results: List of CitationResult objects
            - verified_count: Number of verified citations
            - unverified_count: Number of unverified citations
            - formatted_report: String formatted for LLM prompt
    """
    from pageindex.indian_kanoon_client import verify_citations

    # Extract citations
    citations = extract_citations_from_text(submission_text)

    if not citations:
        return {
            'citations': [],
            'results': [],
            'verified_count': 0,
            'unverified_count': 0,
            'formatted_report': "No citations found in submission."
        }

    # Verify them
    results = verify_citations(citations)

    # Count
    verified_count = sum(1 for r in results if r.status.value == 'verified')
    unverified_count = len(results) - verified_count

    # Format for prompt
    report = format_citation_verification_for_prompt(results)

    return {
        'citations': citations,
        'results': results,
        'verified_count': verified_count,
        'unverified_count': unverified_count,
        'formatted_report': report
    }


# Example usage
if __name__ == '__main__':
    # Example submission text
    sample_text = """
    The petitioner relies on the judgment of the Supreme Court in AIR 2023 SC 1234
    where the Court held that... Additionally, the decision in (2023) 4 SCC 567
    supports this view. The respondent, however, cites AIR 2022 Del 890 which is
    distinguishable on facts.
    """

    print("Extracting citations from sample text...")
    extracted = extract_citations_from_text(sample_text)
    print(f"Found {len(extracted)} citations:")
    for c in extracted:
        print(f"  - {c}")

    print("\\nTo verify these citations, run:")
    print("  python indian_kanoon_setup.py --test")
    print("  python indian_kanoon_setup.py --verify \"AIR 2023 SC 1234\"")
