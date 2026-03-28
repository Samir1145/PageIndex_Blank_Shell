"""
Schema Extractor Agent - __init__.py

This module exports the schema extraction functionality for the legal adjudication domain.
"""

from .agent import (
    run_schema_extractor,
    run_schema_extractor_agent,
    load_default_schema,
    load_all_schemas,
    process_pdf_with_grobid,
)

from .schema import (
    ExtractedField,
    ExtractedSchema,
    SchemaExtractionResult,
)

__all__ = [
    # Main functions
    "run_schema_extractor",
    "run_schema_extractor_agent",
    "load_default_schema",
    "load_all_schemas",
    # Schema models
    "ExtractedField",
    "ExtractedSchema",
    "SchemaExtractionResult",
]
