"""
Schema Extractor Agent for Legal Adjudication Domain

This agent analyzes sample PDF documents and extracts the JSON schema structure
that represents the document type. It uses a two-phase approach:

1. Grobid pre-processing - Extract basic structure (sections, headers, paragraphs)
2. LLM analysis - Map Grobid output to target JSON schema with confidence scores

Usage:
    from pageindex.domains.legal_adjudication.agents.schema_extractor.agent import run_schema_extractor

    result = run_schema_extractor(
        model="claude-sonnet-4-6",
        samples=[
            {"path": "/path/to/sample1.pdf", "type": "arbitral_award"},
            {"path": "/path/to/sample2.pdf", "type": "arbitral_award"},
        ],
        target_schema="arbitral_award"
    )

    print(result.schema_json)  # Extracted schema
    print(result.confidence)   # Overall confidence score
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from datetime import datetime

import instructor
from pydantic import BaseModel, Field
from typing import Literal

from pageindex.utils import llm_completion
from pageindex.domains.legal_adjudication.grobid_client import GrobidClient, GrobidDocument

logger = logging.getLogger(__name__)

# Load default schemas from disk - look in the new location first
SCHEMAS_DIR = Path(__file__).parent.parent.parent / "schemas"


def load_default_schema(schema_name: str) -> Optional[Dict]:
    """Load a default schema from the schemas directory."""
    schema_path = SCHEMAS_DIR / f"{schema_name}.json"
    if schema_path.exists():
        with open(schema_path) as f:
            return json.load(f)
    return None


def load_all_schemas() -> Dict[str, Dict]:
    """Load all available schemas from the schemas directory."""
    schemas = {}
    if SCHEMAS_DIR.exists():
        for schema_file in SCHEMAS_DIR.glob("*.json"):
            schema_name = schema_file.stem
            schemas[schema_name] = load_default_schema(schema_name)
    return schemas


# ============================================================================
# Pydantic Models
# ============================================================================

class ExtractedField(BaseModel):
    """A field extracted from a document with confidence and location info."""
    field_name: str = Field(description="Name of the extracted field")
    field_type: str = Field(description="Type: string, number, date, array, object")
    extracted_value: Optional[Any] = Field(
        description="The extracted value, if available from samples"
    )
    confidence: float = Field(
        ge=0, le=1,
        description="Confidence score (0-1) for this field's extraction"
    )
    confidence_reason: str = Field(
        description="Why this confidence score was assigned"
    )
    sample_locations: List[str] = Field(
        description="Which samples contained this field (for cross-reference)"
    )
    format_hint: Optional[str] = Field(
        description="Format pattern (e.g., 'date: YYYY-MM-DD', 'currency: USD')"
    )


class ExtractedSchema(BaseModel):
    """A schema extracted from document samples."""
    schema_name: str = Field(description="Name of the schema (e.g., 'arbitral_award')")
    document_type: str = Field(description="Type of documents analyzed")
    version: str = Field(default="1.0.0", description="Schema version")

    # Structure definition
    structure: Dict[str, Dict] = Field(
        description="Schema structure with fields, sections, and types"
    )

    # Extraction info
    confidence: float = Field(ge=0, le=1, description="Overall confidence in the schema")
    confidence_reason: str = Field(description="Reasoning for overall confidence")

    # Sample info
    samples_analyzed: int = Field(description="Number of samples analyzed")
    samples_analyzed_paths: List[str] = Field(
        description="Paths to analyzed samples"
    )
    extraction_date: str = Field(default_factory=datetime.now().isoformat)

    # Fallback information
    fallback_used: bool = Field(
        default=False,
        description="Whether fallback to default schema was used"
    )


class SchemaExtractionResult(BaseModel):
    """Result of the schema extraction process."""
    success: bool = Field(description="Whether extraction succeeded")
    schema: Optional[ExtractedSchema] = Field(
        description="Extracted schema if successful"
    )
    warnings: List[str] = Field(
        default_factory=list,
        description="Any warnings during extraction"
    )
    errors: List[str] = Field(
        default_factory=list,
        description="Any errors during extraction"
    )


# ============================================================================
# Agent Functions
# ============================================================================

def run_schema_extractor(
    model: str,
    samples: List[Dict[str, Any]],
    target_schema: Optional[str] = None,
    grobid_server_url: Optional[str] = None
) -> SchemaExtractionResult:
    """
    Run the Schema Extractor Agent to analyze document samples and extract schema.

    Args:
        model: LLM model to use (e.g., 'claude-sonnet-4-6')
        samples: List of sample dicts with 'path' and optional 'type' keys
        target_schema: Optional name of schema to extract (must match file in schemas/)
        grobid_server_url: Optional custom Grobid server URL

    Returns:
        SchemaExtractionResult with extracted schema or error info
    """
    logger.info(f"Schema Extractor starting | samples={len(samples)} | target={target_schema}")

    # Validate samples
    if not samples:
        return SchemaExtractionResult(
            success=False,
            errors=["No samples provided for extraction"]
        )

    # Load target schema if specified
    default_schema = None
    if target_schema:
        default_schema = load_default_schema(target_schema)
        if not default_schema:
            logger.warning(f"No default schema found for '{target_schema}'")

    # Pre-process samples with Grobid
    grobid_client = GrobidClient(server_url=grobid_server_url)

    grobid_docs = []
    grobid_success_count = 0
    warnings = []

    for sample in samples:
        sample_path = sample.get("path")
        sample_type = sample.get("type", "unknown")

        if not sample_path:
            warnings.append(f"Sample missing path: {sample}")
            continue

        if not Path(sample_path).exists():
            warnings.append(f"Sample not found: {sample_path}")
            continue

        logger.info(f"Processing sample with Grobid: {sample_path}")
        doc = grobid_client.process_pdf(sample_path)

        if doc:
            grobid_docs.append(doc)
            grobid_success_count += 1
        else:
            warnings.append(f"Grobid processing failed: {sample_path}")

    if not grobid_docs:
        # All samples failed - use fallback
        logger.warning("All samples failed Grobid processing - using fallback")
        if default_schema:
            return _create_fallback_result(default_schema, samples)
        return SchemaExtractionResult(
            success=False,
            errors=["All samples failed Grobid processing and no fallback available"]
        )

    logger.info(f"Grobid processing complete | success={grobid_success_count}/{len(samples)}")

    # Extract schema using LLM
    if target_schema and default_schema:
        # Use the default schema as a template
        extracted_schema = _extract_with_template(
            model=model,
            grobid_docs=grobid_docs,
            default_schema=default_schema,
            samples=samples
        )
    else:
        # Extract structure from scratch
        extracted_schema = _extract_from_scratch(
            model=model,
            grobid_docs=grobid_docs,
            samples=samples
        )

    return SchemaExtractionResult(
        success=True,
        schema=extracted_schema,
        warnings=warnings
    )


def _extract_with_template(
    model: str,
    grobid_docs: List[GrobidDocument],
    default_schema: Dict,
    samples: List[Dict]
) -> ExtractedSchema:
    """
    Extract schema by mapping Grobid output to a template.
    Uses the default schema as a guide for what to extract.
    """
    # Build prompt for template-based extraction
    prompt = _build_template_extraction_prompt(grobid_docs, default_schema, samples)

    # Call LLM
    response = llm_completion(model=model, prompt=prompt)

    # Parse response
    json_str = response.strip()
    schema_data = json.loads(json_str)

    # Calculate confidence based on sample consistency
    confidence = _calculate_extraction_confidence(grobid_docs, default_schema)

    return ExtractedSchema(
        schema_name=default_schema.get("document_type", "extracted"),
        document_type=default_schema.get("document_type", "unknown"),
        version=default_schema.get("version", "1.0.0"),
        structure=schema_data.get("structure", default_schema.get("structure", {})),
        confidence=confidence,
        confidence_reason=_generate_confidence_reason(confidence, len(grobid_docs)),
        samples_analyzed=len(grobid_docs),
        samples_analyzed_paths=[s.get("path", "") for s in samples],
        fallback_used=False
    )


def _extract_from_scratch(
    model: str,
    grobid_docs: List[GrobidDocument],
    samples: List[Dict]
) -> ExtractedSchema:
    """
    Extract schema from scratch without a template.
    LLM identifies structure from Grobid output.
    """
    # Build prompt for scratch extraction
    prompt = _build_scratch_extraction_prompt(grobid_docs, samples)

    # Call LLM
    response = llm_completion(model=model, prompt=prompt)

    # Parse response
    json_str = response.strip()
    schema_data = json.loads(json_str)

    return ExtractedSchema(
        schema_name=schema_data.get("schema_name", "extracted"),
        document_type=schema_data.get("document_type", "unknown"),
        version=schema_data.get("version", "1.0.0"),
        structure=schema_data.get("structure", {}),
        confidence=schema_data.get("confidence", 0.5),
        confidence_reason="Structure identified from document samples",
        samples_analyzed=len(grobid_docs),
        samples_analyzed_paths=[s.get("path", "") for s in samples],
        fallback_used=False
    )


def _create_fallback_result(default_schema: Dict, samples: List[Dict]) -> SchemaExtractionResult:
    """Create a result using the fallback default schema."""
    return SchemaExtractionResult(
        success=True,
        schema=ExtractedSchema(
            schema_name=default_schema.get("document_type", "extracted"),
            document_type=default_schema.get("document_type", "unknown"),
            version=default_schema.get("version", "1.0.0"),
            structure=default_schema.get("structure", {}),
            confidence=0.3,  # Lower confidence for fallback
            confidence_reason="Using default schema due to extraction issues",
            samples_analyzed=len(samples),
            samples_analyzed_paths=[s.get("path", "") for s in samples],
            fallback_used=True
        )
    )


# ============================================================================
# Prompt Building
# ============================================================================

def _build_template_extraction_prompt(
    grobid_docs: List[GrobidDocument],
    default_schema: Dict,
    samples: List[Dict]
) -> str:
    """Build prompt for template-based schema extraction."""

    # Format Grobid docs for prompt
    grobid_context = []
    for doc in grobid_docs:
        doc_info = f"""
## Document: {doc.filename}
- Title: {doc.title or 'N/A'}
- Sections: {len(doc.sections)}
- Page Count: {doc.page_count}

### Sections:
"""
        for section in doc.sections[:10]:  # Limit to first 10 sections
            doc_info += f"- {section.title or 'Untitled'}: {section.text[:100]}...\n"
        grobid_context.append(doc_info)

    # Format default schema for prompt
    schema_template = json.dumps(default_schema, indent=2)[:2000]  # Limit size

    prompt = f"""You are a Schema Extraction Agent. Your task is to analyze document samples and extract a JSON schema structure.

## Default Schema Template (Target Format)
This is the expected schema structure for this document type:

{schema_template}

## Document Analysis (Grobid Output)

{"\\n\\n".join(grobid_context)}

## Your Task

1. Analyze the Grobid output from each sample document
2. Map the content to the default schema structure
3. Identify which fields are present and their types
4. Extract values where consistently present across samples

## Output Format

Return a JSON object with:
- "schema_name": Name of the extracted schema
- "document_type": Type of documents analyzed
- "version": Schema version (keep same as template if possible)
- "structure": The extracted schema structure matching the template

## Confidence Scoring

Calculate confidence as average across fields:
- 1.0: Field consistently present and extractable across all samples
- 0.7-0.9: Field present in most samples with consistent format
- 0.4-0.6: Field present in some samples
- < 0.4: Field not reliably extractable

## Instructions
- Return ONLY valid JSON
- Do not include markdown code blocks
- Use the schema name and structure from the template
- Only modify fields where samples show clear patterns different from template
"""
    return prompt


def _build_scratch_extraction_prompt(
    grobid_docs: List[GrobidDocument],
    samples: List[Dict]
) -> str:
    """Build prompt for scratch schema extraction."""

    grobid_context = []
    for doc in grobid_docs:
        doc_info = f"""
## Document: {doc.filename}
- Title: {doc.title or 'N/A'}
- Sections: {len(doc.sections)}
- Page Count: {doc.page_count}

### Sections:
"""
        for section in doc.sections[:15]:
            doc_info += f"- {section.title or 'Untitled'}\n"
        grobid_context.append(doc_info)

    prompt = f"""You are a Schema Extraction Agent. Analyze document samples to identify and extract the JSON schema structure.

## Document Analysis (Grobid Output)

{"\\n\\n".join(grobid_context)}

## Your Task

1. Identify the document type from structure and content
2. Extract the hierarchical schema structure
3. Define fields for each section/element
4. Determine data types (string, number, date, array, object)

## Output Format

Return a JSON object with:
```json
{{
  "schema_name": "document_type_name",
  "document_type": "description of document type",
  "version": "1.0.0",
  "structure": {{
    "section_name": {{
      "description": "What this section contains",
      "fields": {{
        "field_name": {{
          "type": "string|number|date|array|object",
          "description": "Field description"
        }}
      }}
    }}
  }},
  "confidence": 0.0-1.0,
  "confidence_reason": "Why this confidence score"
}}
```

## Confidence Scoring
- 0.8-1.0: Clear structure, consistent across samples
- 0.5-0.7: Some variation but pattern recognizable
- < 0.5: Unclear or inconsistent structure

## Instructions
- Return ONLY valid JSON
- Do not include markdown code blocks
- Be conservative with confidence scores
- Include 'array' fields where multiple items exist
"""
    return prompt


def _calculate_extraction_confidence(
    grobid_docs: List[GrobidDocument],
    default_schema: Dict
) -> float:
    """
    Calculate confidence score based on sample consistency.

    Checks:
    1. Are expected sections present in all documents?
    2. Are field patterns consistent?
    3. How many documents were analyzed?
    """
    if not grobid_docs:
        return 0.0

    # Count how many docs have each expected section
    expected_sections = set()
    for section_name in default_schema.get("structure", {}).keys():
        expected_sections.add(section_name.lower())

    section_coverage = {sec: 0 for sec in expected_sections}

    for doc in grobid_docs:
        doc_section_titles = {s.title.lower() if s.title else "" for s in doc.sections}
        for section in expected_sections:
            if section in doc_section_titles or any(section in t for t in doc_section_titles):
                section_coverage[section] += 1

    # Calculate average coverage
    if expected_sections:
        avg_coverage = sum(section_coverage.values()) / len(expected_sections)
        coverage_score = avg_coverage / len(grobid_docs)
    else:
        coverage_score = 0.5

    # Bonus for sample size
    size_bonus = min(len(grobid_docs) * 0.1, 0.2)  # Max 0.2 for 20+ samples

    return min(coverage_score + size_bonus, 1.0)


def _generate_confidence_reason(confidence: float, sample_count: int) -> str:
    """Generate human-readable confidence reason."""
    if confidence >= 0.8:
        return f"High confidence: {sample_count} samples show consistent structure"
    elif confidence >= 0.5:
        return f"Moderate confidence: {sample_count} samples, some variation observed"
    else:
        return f"Lower confidence: {sample_count} samples with significant variation"


# ============================================================================
# Agent Runner (Wrapper)
# ============================================================================

def run_schema_extractor_agent(
    model: str,
    samples: List[str],
    target_schema: Optional[str] = None,
    grobid_url: Optional[str] = None
) -> Dict[str, Any]:
    """
    Simple agent runner that processes PDF paths directly.

    Args:
        model: LLM model to use
        samples: List of PDF file paths
        target_schema: Optional schema name to target
        grobid_url: Optional Grobid server URL

    Returns:
        Result dict with schema and metadata
    """
    sample_dicts = [{"path": path} for path in samples]

    result = run_schema_extractor(
        model=model,
        samples=sample_dicts,
        target_schema=target_schema,
        grobid_server_url=grobid_url
    )

    if result.success and result.schema:
        return {
            "success": True,
            "schema": result.schema.model_dump(),
            "warnings": result.warnings
        }

    return {
        "success": False,
        "errors": result.errors,
        "warnings": result.warnings
    }


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Schema Extractor Agent")
    parser.add_argument("--samples", nargs="+", required=True, help="PDF sample paths")
    parser.add_argument("--model", default="claude-sonnet-4-6", help="LLM model")
    parser.add_argument("--target", help="Target schema name")
    parser.add_argument("--grobid", default=None, help="Grobid server URL")
    parser.add_argument("--output", help="Output file path")

    args = parser.parse_args()

    result = run_schema_extractor_agent(
        model=args.model,
        samples=args.samples,
        target_schema=args.target,
        grobid_url=args.grobid
    )

    if args.output:
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Output written to {args.output}")
    else:
        print(json.dumps(result, indent=2))
