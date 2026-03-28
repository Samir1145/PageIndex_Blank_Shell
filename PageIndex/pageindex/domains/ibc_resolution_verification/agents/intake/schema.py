"""
Intake Agent Schema - Document Intake for IBC Resolution Plan Verification
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime


class ExtractedDocumentInfo(BaseModel):
    """Extracted information from a single document."""
    document_type: str  # information_memorandum or resolution_plan
    title: Optional[str] = None
    pages_extracted: int = 0
    text_length: int = 0
    key_sections_found: List[str] = Field(default_factory=list)


class ExtractedPartyInfo(BaseModel):
    """Extracted party information."""
    name: Optional[str] = None
    address: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None


class ExtractedCorporateDebtorInfo(BaseModel):
    """Extracted corporate debtor information."""
    name: Optional[str] = None
    address: Optional[str] = None
    incorporation_date: Optional[str] = None
    reg_number: Optional[str] = None
    business_activity: Optional[str] = None
    financial_details: Optional[Dict[str, Any]] = None


class ExtractedResolutionApplicantInfo(BaseModel):
    """Extracted resolution applicant information."""
    name: Optional[str] = None
    type: Optional[str] = None  # individual, corporate, partnership
    address: Optional[str] = None
    background: Optional[str] = None
    experience: Optional[str] = None


class ExtractedCreditorInfo(BaseModel):
    """Extracted creditor information."""
    name: str
    class_type: str  # financial_creditors, operational_creditors, workmen, etc.
    claim_amount: float
    admitted_amount: Optional[float] = None
    secured: bool = False


class IntakeOutput(BaseModel):
    """Output from Document Intake stage."""
    corporate_debtor: ExtractedCorporateDebtorInfo
    resolution_applicant: ExtractedResolutionApplicantInfo
    documents: List[ExtractedDocumentInfo]
    creditors: List[ExtractedCreditorInfo]
    extraction_summary: Dict[str, Any]
    confidence_score: float
    missing_info: List[str] = Field(default_factory=list)
