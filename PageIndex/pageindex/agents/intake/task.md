# Document Intake Agent — Task Template

## Input Documents

### Information Memorandum (IM)
```
{{information_memorandum_text}}
```

### Resolution Plan (RP)
```
{{resolution_plan_text}}
```

### Matter Details
- **Corporate Debtor Name**: {{corporate_debtor_name}}
- **Resolution Applicant**: {{resolution_applicant_name}}
- **Insolvency Type**: {{insolvency_type}}
- **RP Name**: {{rp_name}}

## Your Task

Perform a LIGHTWEIGHT extraction of key information needed for IBC resolution plan verification.

## Extraction Checklist

### Part 1: Corporate Debtor Profile (from IM)
- [ ] Name and registered address
- [ ] Incorporation date and registration number
- [ ] Principal business activity
- [ ] Key financial metrics (revenue, liabilities, assets)
- [ ] Reasons for corporate insolvency

### Part 2: Resolution Applicant Profile (from RP)
- [ ] Name and type (individual/corporate/partnership)
- [ ] Registered address
- [ ] Contact information
- [ ] Background and experience
- [ ] Any related party disclosure

### Part 3: Document Structure Analysis
- [ ] List key sections in Information Memorandum
- [ ] List key sections in Resolution Plan
- [ ] Page count estimates
- [ ] Text length metrics

### Part 4: Creditor Claims Extraction
- [ ] List all creditor names mentioned
- [ ] Creditor class type (financial, operational, workmen, etc.)
- [ ] Claim amounts if stated
- [ ] Secured vs unsecured indicators

### Part 5: Missing Information Flagging
- [ ] What information would help eligibility check?
- [ ] What's needed for Regulation 38 compliance?
- [ ] What's needed for financial assessment?
- [ ] What's needed for final verification report?

## Output Format

Provide your analysis in the following JSON structure:

```json
{
  "corporate_debtor": {
    "name": "...",
    "address": "...",
    "incorporation_date": "...",
    "reg_number": "...",
    "business_activity": "...",
    "financial_details": {
      "revenue": "...",
      "liabilities": "...",
      "assets": "..."
    }
  },
  "resolution_applicant": {
    "name": "...",
    "type": "...",
    "address": "...",
    "contact_person": "...",
    "email": "...",
    "phone": "...",
    "background": "...",
    "experience": "..."
  },
  "documents": [
    {
      "document_type": "information_memorandum",
      "key_sections_found": [...],
      "text_length": ...
    },
    {
      "document_type": "resolution_plan",
      "key_sections_found": [...],
      "text_length": ...
    }
  ],
  "creditors": [
    {
      "name": "...",
      "class_type": "...",
      "claim_amount": ...,
      "admitted_amount": ...,
      "secured": true/false
    }
  ],
  "extraction_summary": {
    "im_pages": ...,
    "rp_pages": ...,
    "key_sections_im": [...],
    "key_sections_rp": [...]
  },
  "confidence_score": 75,
  "missing_info": ["list of items needing clarification"]
}
```

## Instructions

1. **Light extraction only**: Extract what's explicitly stated
2. **Flag gaps**: Document what's missing for later stages
3. **No assumptions**: Don't infer facts not in documents
4. **Be conservative**: Use ranges when exact values unclear

## Missing Information Guide

**For Section 29A Check** (Eligibility):
- Applicant's related party connections
- Past disqualifications or insolvencies
- NPA status or wilful default history

**For Regulation 38 Check** (Compliance):
- Payment proposals with amounts/timelines
- Implementation supervision mechanism
- Source of funds details
- Capital structure changes

**For Financial Check** (Viability):
- Detailed cash flow projections
- Working capital bridge details
- Regulatory approval timeline
- DSCR and other financial ratios

**For Final Report** (Verification):
- Complete creditor class-wise payout comparison
- Haircut analysis with consent documentation
- Section 30 compliance evidence

---

Analyze carefully. Your extraction quality determines how much work later stages need to do.