"""
Schema Extractor Agent - Output Models

This module defines the Pydantic models for the Schema Extractor Agent output.
The agent analyzes document samples and extracts JSON schema structure.
"""

from pydantic import BaseModel, Field
from typing import Dict, List, Optional, Any
from datetime import datetime


class ExtractedField(BaseModel):
    """
    A field extracted from documents with confidence and location info.
    """
    field_name: str = Field(description="Name of the extracted field")
    field_type: str = Field(
        description="Type: string, number, date, array, object"
    )
    confidence: float = Field(
        ge=0, le=1,
        description="Confidence score (0-1) for this field's extraction"
    )
    sample_locations: List[str] = Field(
        description="Which samples contained this field"
    )
    format_hint: Optional[str] = Field(
        default=None,
        description="Format pattern (e.g., 'date: YYYY-MM-DD')"
    )


class ExtractedSchema(BaseModel):
    """
    A schema extracted from document samples.
    """
    schema_name: str = Field(description="Name of the extracted schema")
    document_type: str = Field(description="Type of documents analyzed")
    version: str = Field(default="1.0.0")

    structure: Dict[str, Dict] = Field(
        description="Schema structure with fields and types"
    )

    confidence: float = Field(ge=0, le=1)
    confidence_reason: str = Field(
        description="Reasoning for confidence score"
    )

    samples_analyzed: int = Field(
        description="Number of samples analyzed"
    )
    samples_analyzed_paths: List[str] = Field(
        description="Paths to analyzed samples"
    )
    extraction_date: str = Field(default_factory=datetime.now().isoformat)

    fallback_used: bool = Field(
        default=False,
        description="Whether fallback to default schema was used"
    )


class SchemaExtractionResult(BaseModel):
    """
    Result of the schema extraction process.
    """
    success: bool = Field(description="Whether extraction succeeded")
    schema: Optional[ExtractedSchema] = Field(
        default=None,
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
