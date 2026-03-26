"""
Intake Agent - Document Intake for IBC Resolution Plan Verification Pipeline
"""

import json
import logging
from typing import Dict, Any, Optional

from pageindex.utils import llm_completion
from pageindex.agents.intake.schema import (
    IntakeOutput,
    ExtractedDocumentInfo,
    ExtractedCorporateDebtorInfo,
    ExtractedResolutionApplicantInfo,
    ExtractedCreditorInfo,
)

log = logging.getLogger(__name__)


def run_intake_agent(
    model: str,
    information_memorandum_text: str,
    resolution_plan_text: str,
    corporate_debtor_name: str,
    resolution_applicant_name: str,
    insolvency_type: str = "cirp",
) -> IntakeOutput:
    """
    Run the Document Intake Agent to extract key information from IM and Resolution Plan.

    This agent performs a lightweight extraction of:
    1. Corporate Debtor profile
    2. Resolution Applicant profile
    3. Key sections in each document
    4. Creditors mentioned in documents

    Args:
        model: LLM model to use
        information_memorandum_text: Full text of Information Memorandum
        resolution_plan_text: Full text of Resolution Plan
        corporate_debtor_name: Name of corporate debtor
        resolution_applicant_name: Name of resolution applicant
        insolvency_type: "cirp" or "pre_pack"

    Returns:
        IntakeOutput with extracted information
    """
    # Build the prompt
    prompt = f"""You are the Document Intake Agent for an IBC resolution plan verification pipeline.

Your task is to perform a LIGHTWEIGHT extraction of key information from the Information Memorandum and Resolution Plan.

## Input Documents

### Information Memorandum (IM)
{information_memorandum_text[:8000] if len(information_memorandum_text) > 8000 else information_memorandum_text}

### Resolution Plan (RP)
{resolution_plan_text[:8000] if len(resolution_plan_text) > 8000 else resolution_plan_text}

## Matter Details
- Corporate Debtor Name: {corporate_debtor_name}
- Resolution Applicant: {resolution_applicant_name}
- Insolvency Type: {insolvency_type}

## Your Task - Light Extraction Only

1. **Extract Corporate Debtor Info** from IM:
   - Name, Address, Incorporation Date, Reg Number
   - Business activity description
   - Any financial highlights (revenue, liabilities, assets)

2. **Extract Resolution Applicant Info** from RP:
   - Name, Type (individual/corporate/partnership)
   - Address, Contact info
   - Background/experience mentioned

3. **List Key Sections Found** in each document:
   - For IM: sections about CD, RPs, CIRP process, asset details
   - For RP: sections about applicant, payment proposals, implementation plan

4. **Extract Creditors** if mentioned in documents:
   - Creditor name
   - Class type (financial_creditors, operational_creditors, workmen, etc.)
   - Claim amount if mentioned
   - Secured or unsecured

5. **Identify Missing Information** that would be needed for full verification

## Output Format (JSON only - no other text)

Provide your extraction in this JSON structure:

```json
{{
  "corporate_debtor": {{
    "name": "{corporate_debtor_name}",
    "address": "...",
    "incorporation_date": "...",
    "reg_number": "...",
    "business_activity": "...",
    "financial_details": {{
      "revenue": "...",
      "liabilities": "...",
      "assets": "..."
    }}
  }},
  "resolution_applicant": {{
    "name": "{resolution_applicant_name}",
    "type": "...",
    "address": "...",
    "contact_person": "...",
    "email": "...",
    "phone": "...",
    "background": "...",
    "experience": "..."
  }},
  "documents": [
    {{
      "document_type": "information_memorandum",
      "title": "...",
      "pages_extracted": ...,
      "text_length": ...,
      "key_sections_found": [...]
    }},
    {{
      "document_type": "resolution_plan",
      "title": "...",
      "pages_extracted": ...,
      "text_length": ...,
      "key_sections_found": [...]
    }}
  ],
  "creditors": [
    {{
      "name": "...",
      "class_type": "...",
      "claim_amount": ...,
      "admitted_amount": ...,
      "secured": true/false
    }}
  ],
  "extraction_summary": {{
    "im_pages": ...,
    "rp_pages": ...,
    "im_text_length": ...,
    "rp_text_length": ...,
    "key_sections_im": [...],
    "key_sections_rp": [...]
  }},
  "confidence_score": 75,
  "missing_info": ["list of items needing clarification"]
}}
```

## Instructions
- Be conservative in extraction - only state what is explicitly in documents
- Flag any missing information that would be needed for later verification stages
- Don't assume facts not stated
- Keep financial estimates conservative
- Return ONLY valid JSON, no other text
"""

    try:
        # Call LLM - llm_completion returns text content
        response = llm_completion(
            model=model,
            prompt=prompt
        )

        # Parse JSON response
        output_data = json.loads(response)

        # Build output object
        return IntakeOutput(
            corporate_debtor=ExtractedCorporateDebtorInfo(
                name=corporate_debtor_name,
                address=output_data.get("corporate_debtor", {}).get("address"),
                incorporation_date=output_data.get("corporate_debtor", {}).get("incorporation_date"),
                reg_number=output_data.get("corporate_debtor", {}).get("reg_number"),
                business_activity=output_data.get("corporate_debtor", {}).get("business_activity"),
                financial_details=output_data.get("corporate_debtor", {}).get("financial_details"),
            ),
            resolution_applicant=ExtractedResolutionApplicantInfo(
                name=resolution_applicant_name,
                type=output_data.get("resolution_applicant", {}).get("type"),
                address=output_data.get("resolution_applicant", {}).get("address"),
                background=output_data.get("resolution_applicant", {}).get("background"),
                experience=output_data.get("resolution_applicant", {}).get("experience"),
            ),
            documents=[
                ExtractedDocumentInfo(
                    document_type="information_memorandum",
                    key_sections_found=output_data.get("documents", [{}])[0].get("key_sections_found", [])[:10],
                    text_length=len(information_memorandum_text)
                ),
                ExtractedDocumentInfo(
                    document_type="resolution_plan",
                    key_sections_found=output_data.get("documents", [{}])[1].get("key_sections_found", [])[:10],
                    text_length=len(resolution_plan_text)
                )
            ],
            creditors=[
                ExtractedCreditorInfo(
                    name=c.get("name", "Unknown"),
                    class_type=c.get("class_type", "operational_creditors"),
                    claim_amount=c.get("claim_amount", 0),
                    admitted_amount=c.get("admitted_amount"),
                    secured=c.get("secured", False)
                )
                for c in output_data.get("creditors", [])
            ],
            extraction_summary=output_data.get("extraction_summary", {}),
            confidence_score=output_data.get("confidence_score", 50),
            missing_info=output_data.get("missing_info", [])
        )

    except Exception as e:
        log.error("Intake agent failed: %s", str(e))
        # Return minimal output on failure
        return IntakeOutput(
            corporate_debtor=ExtractedCorporateDebtorInfo(name=corporate_debtor_name),
            resolution_applicant=ExtractedResolutionApplicantInfo(name=resolution_applicant_name),
            documents=[
                ExtractedDocumentInfo(document_type="information_memorandum", text_length=len(information_memorandum_text)),
                ExtractedDocumentInfo(document_type="resolution_plan", text_length=len(resolution_plan_text))
            ],
            creditors=[],
            extraction_summary={
                "im_text_length": len(information_memorandum_text),
                "rp_text_length": len(resolution_plan_text),
                "error": str(e)
            },
            confidence_score=0,
            missing_info=["Extraction failed: " + str(e)]
        )


def run_intake_agent_sync(
    model: str,
    information_memorandum_text: str,
    resolution_plan_text: str,
    corporate_debtor_name: str,
    resolution_applicant_name: str,
    insolvency_type: str = "cirp",
) -> IntakeOutput:
    """
    Synchronous wrapper for intake agent.
    Currently just calls run_intake_agent directly.
    """
    return run_intake_agent(
        model=model,
        information_memorandum_text=information_memorandum_text,
        resolution_plan_text=resolution_plan_text,
        corporate_debtor_name=corporate_debtor_name,
        resolution_applicant_name=resolution_applicant_name,
        insolvency_type=insolvency_type,
    )
