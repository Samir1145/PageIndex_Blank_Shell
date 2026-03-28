# Contract Analysis Workflows
## Complete Reference Guide

---

## Overview

The Contract Analysis domain provides 6 primary workflows and dozens of sub-tasks. Each workflow combines agents to deliver specific business outcomes.

---

## 1. Quick Extraction (5 min)

### Purpose
Fast extraction of key contract data for quick overview.

### Workflow
```
User uploads contract
      ↓
Extractor Agent (parallel extraction)
├─ Extract Dates & Deadlines
├─ Extract Commercial Terms
└─ Extract Legal Terms
      ↓
Output JSON + Summary
```

### Inputs
- Single contract (PDF, DOCX, or text)

### Outputs
```
{
  "extraction_type": "quick_extraction",
  "extracted_dates": {
    "critical_dates": [...],
    "deadlines": [...]
  },
  "commercial_terms": {
    "pricing": [...],
    "payment_terms": [...]
  },
  "legal_terms": {
    "governing_law": "...",
    "dispute_resolution": "..."
  },
  "summary": "..."
}
```

### Use Cases
- Get quick overview of contract
- Build contract database
- Prepare for detailed review
- Present key terms to stakeholders

### Time
**2-3 minutes**

### Cost
Per-token (fast model)

---

## 2. Full Contract Review (10 min)

### Purpose
Comprehensive analysis including extraction and risk assessment.

### Workflow
```
User uploads contract
      ↓
Extractor (all extractions)
      ↓
Risk Assessor (analyze extracted terms)
      ↓
Drafter (generate amendment suggestions)
      ↓
Consolidated Report + Recommendations
```

### Inputs
- Single contract
- Risk assessment preferences (optional)
- Amendment focus areas (optional)

### Outputs
```
{
  "extraction_type": "full_review",
  "extractions": {...},
  "risk_assessment": {
    "risks": [...],
    "overall_rating": "High",
    "critical_issues": [...]
  },
  "suggested_amendments": [
    {
      "clause": "Section 8.2",
      "current_text": "...",
      "recommended_change": "...",
      "rationale": "..."
    }
  ],
  "executive_summary": "..."
}
```

### Use Cases
- Incoming vendor contract review
- Internal contract audit
- Pre-negotiation analysis
- Negotiate improvements
- Prepare legal review memo

### Time
**5-10 minutes**

### Cost
Per-token (mix of fast and balanced models)

### Human Review Gate
After risk assessment, before finalizing

---

## 3. Deal Verification (5 min)

### Purpose
Verify that finalized agreement reflects original deal terms.

### Workflow
```
User uploads agreement + deal terms (LOI/Term Sheet)
      ↓
Extractor (extract from both documents)
      ↓
Deal Verifier (compare terms)
      ↓
Verification Report
```

### Inputs
- Final signed agreement (PDF, DOCX)
- Deal terms document (Term Sheet, LOI, MOU, Commitment Letter)

### Outputs
```
{
  "verification_type": "deal_verification",
  "deal_terms": "Term Sheet dated 2024-01-15",
  "agreement": "Service Agreement v2.5",
  "term_verification": [
    {
      "term": "Monthly Fee",
      "deal_terms_version": "$50,000/month",
      "agreement_version": "$50,000/month",
      "status": "MATCHES"
    },
    {
      "term": "Liability Cap",
      "deal_terms_version": "12 months fees",
      "agreement_version": "Unlimited",
      "status": "MISMATCH",
      "risk_level": "Critical"
    }
  ],
  "verification_status": "REQUIRES_DISCUSSION",
  "critical_mismatches": [...],
  "ready_for_execution": false
}
```

### Use Cases
- Before signing agreement
- Due diligence in M&A
- Verify negotiation results
- Close document
- Internal deal validation

### Time
**3-5 minutes**

### Cost
Per-token (balanced model)

### Human Review Gate
Required - cannot execute without approval

---

## 4. Multi-Document Comparison (5 min)

### Purpose
Compare versions or similar agreements to identify changes.

### Workflow
```
User uploads 2+ contracts
      ↓
Extractor (extract from each)
      ↓
Comparator (identify differences)
      ↓
Comparison Report with Highlighted Changes
```

### Inputs
- Minimum 2 contracts:
  - Different versions of same agreement, OR
  - Similar agreements (e.g., multiple vendor contracts), OR
  - Precedent + draft

### Outputs
```
{
  "comparison_type": "version_comparison",
  "documents_compared": ["v1.0", "v2.0"],
  "differences": [
    {
      "term": "Liability Cap",
      "v1": "Unlimited",
      "v2": "$1M annual, $3M aggregate",
      "significance": "Critical",
      "impact": "Significantly reduces our exposure"
    }
  ],
  "critical_changes": [
    "Added termination for convenience clause",
    "Reduced liability cap from unlimited to $1M"
  ],
  "summary": "v2.0 significantly more favorable to vendor"
}
```

### Use Cases
- Track contract revisions
- Compare vendor proposals
- Identify negotiation changes
- Track evolving terms
- Prepare version comparison memo

### Time
**3-5 minutes**

### Cost
Per-token (fast + balanced)

---

## 5. Amendment Generation (5 min)

### Purpose
Generate well-formatted amendments to existing agreements.

### Workflow
```
User uploads agreement + change instructions
      ↓
Extractor (understand structure)
      ↓
Drafter (generate amendment)
      ↓
Formatted Amendment (multiple versions)
```

### Inputs
- Base agreement
- Amendment instructions (what to change and why)
- Optional: desired amendment style (restatement/mark-changes/clean)

### Outputs
```
{
  "amendment_type": "amendment_generated",
  "base_agreement": "Service Agreement v2.0",
  "amendment_number": "Amendment No. 1",
  "amendment_date": "2024-03-27",
  "effective_date": "2024-04-01",

  "amendments": [
    {
      "change_type": "MODIFY",
      "section": "3.1",
      "title": "Fee Structure",
      "original": "Monthly fee of $50,000",
      "new": "Monthly fee of $55,000, with annual 3% escalation",
      "rationale": "Reflect negotiated increase and inflation adjustment"
    }
  ],

  "formatted_amendment": "[Full amendment document text]",
  "marked_version": "[With deletions and insertions shown]",
  "clean_version": "[Final result without marks]",

  "summary": "Amendment modifies fee structure (increase to $55,000/month with 3% annual escalation) and extends term by 1 year"
}
```

### Use Cases
- Modify existing agreement
- Update pricing or terms
- Extend agreement
- Address specific changes
- Generate formal amendment for signature

### Time
**5 minutes**

### Cost
Per-token (powerful model)

### Human Review Gate
Required before finalizing

---

## 6. Closing Coordination (5 min)

### Purpose
Generate comprehensive closing checklist for transactions.

### Workflow
```
User uploads deal terms + transaction documents
      ↓
Extractor (extract dates, obligations)
      ↓
Closing Specialist (build checklist)
      ↓
Closing Checklist with Task Management
```

### Inputs
- Deal terms / agreements
- Transaction documents
- Optional: Parties' preferred task owners

### Outputs
```
{
  "closing_type": "closing_checklist",
  "deal_name": "ABC Corp Acquisition",
  "closing_date": "2024-06-30",

  "tasks": [
    {
      "task_id": "CL-001",
      "title": "Execute purchase agreement signature pages",
      "responsible_party": "General Counsel (Buyer)",
      "deadline": "2024-06-28",
      "priority": "CRITICAL",
      "dependencies": ["CL-003", "CL-005"],
      "estimated_hours": 2,
      "status": "Not Started"
    },
    ...
  ],

  "total_tasks": 47,
  "critical_path": "Execute agreements → Board approvals → Regulatory filings → Funding release → Close",
  "critical_tasks": ["CL-001", "CL-002", "CL-007", "CL-012"],

  "document_checklist": [
    "Final purchase agreement (executed)",
    "Certificates of good standing (all parties)",
    "Board resolutions (all parties)",
    "Officer certificates",
    "Bring-down representations & warranties"
  ],

  "condition_checklist": [
    "Regulatory approval received",
    "Third-party consents obtained",
    "Representations & warranties confirmed",
    "No material adverse change",
    "Financing confirmed"
  ],

  "risk_flagged_items": [
    "CL-012: Regulatory approval - 30 day risk if delayed",
    "CL-018: Third-party consent from customer X - may not be obtainable"
  ]
}
```

### Use Cases
- M&A transaction closing
- Real estate closing coordination
- Complex transaction management
- Multi-party coordination
- Critical path planning

### Time
**3-5 minutes**

### Cost
Per-token (fast + balanced)

### Export Options
- Task spreadsheet (CSV)
- Project management tool import
- Email notifications
- Calendar invites

---

## Workflow Comparison Matrix

```
┌─────────────────┬──────────┬──────────┬──────────┬──────────┬──────────┬──────────┐
│ Workflow        │ Quick    │ Full     │ Deal     │ Compare  │ Amendment│ Closing  │
│                 │ Extrac   │ Review   │ Verif    │ Docs     │ Generate │ Coord    │
├─────────────────┼──────────┼──────────┼──────────┼──────────┼──────────┼──────────┤
│ Time            │ 2-3m     │ 5-10m    │ 3-5m     │ 3-5m     │ 5m       │ 3-5m     │
│ Agents Used     │ 1        │ 3        │ 2        │ 2        │ 2        │ 2        │
│ Input Docs      │ 1        │ 1        │ 2        │ 2+       │ 1+notes  │ 1+       │
│ Human Gate      │ No       │ Yes      │ Yes      │ No       │ Yes      │ No       │
│ Complexity      │ Low      │ High     │ Medium   │ Medium   │ Medium   │ Medium   │
│ Best For        │ Overview │ Deep     │ Due      │ Revisions│ Quick    │ Proj     │
│                 │          │ Review   │ Diligence│ Tracking │ Updates  │ Mgmt     │
└─────────────────┴──────────┴──────────┴──────────┴──────────┴──────────┴──────────┘
```

---

## Common Workflow Combinations

### "I just received a vendor contract"
1. **Quick Extraction** (2 min) — Get overview
2. **Full Review** (8 min) — See issues
3. **Generate Amendment** (5 min) — Fix critical issues
- **Total Time**: ~15 minutes

### "We're doing M&A and need to close fast"
1. **Quick Extraction** (2 min) — Overview
2. **Deal Verification** (5 min) — Check terms
3. **Closing Coordination** (5 min) — Build checklist
4. **Parallel**: Full Review (8 min) — Deep analysis
- **Total Time**: ~15 minutes (parallel execution)

### "Compare two contract versions"
1. **Multi-Document Comparison** (5 min) — Identify changes
2. **Full Review** on v2 (8 min) — Deep analysis of new version
- **Total Time**: ~13 minutes

### "Update an existing agreement"
1. **Amendment Generation** (5 min) — Draft changes
2. **Full Review** (8 min) — Check for issues
- **Total Time**: ~13 minutes

---

## API Integration

### Quick Extraction Endpoint
```bash
POST /api/contracts/extract
Content-Type: multipart/form-data

Request:
{
  "file": <PDF/DOCX>,
  "extractions": ["dates", "commercial_terms", "legal_terms"],
  "format": "json" | "markdown"
}

Response:
{
  "extraction_id": "ext-12345",
  "status": "completed",
  "extracted_dates": {...},
  "commercial_terms": {...},
  "legal_terms": {...}
}
```

### Full Review Endpoint
```bash
POST /api/contracts/review
Content-Type: multipart/form-data

Request:
{
  "file": <PDF/DOCX>,
  "include_risk_assessment": true,
  "include_amendment_suggestions": true,
  "custom_risk_categories": ["FINANCIAL", "LEGAL"]
}

Response:
{
  "review_id": "rev-12345",
  "status": "pending_review",
  "extractions": {...},
  "risk_assessment": {...},
  "suggested_amendments": [...]
}
```

### Deal Verification Endpoint
```bash
POST /api/contracts/verify-deal
Content-Type: multipart/form-data

Request:
{
  "agreement_file": <PDF/DOCX>,
  "deal_terms_file": <PDF/DOCX>,
  "deal_terms_type": "term_sheet" | "loi" | "mou"
}

Response:
{
  "verification_id": "ver-12345",
  "status": "requires_review",
  "matching_terms": 12,
  "mismatched_terms": 2,
  "critical_issues": [...]
}
```

### Amendment Generation Endpoint
```bash
POST /api/contracts/generate-amendment
Content-Type: multipart/form-data

Request:
{
  "base_agreement": <PDF/DOCX>,
  "changes": [
    {
      "section": "3.1",
      "type": "modify",
      "description": "Increase monthly fee from $50K to $55K"
    }
  ],
  "amendment_style": "clean" | "marked" | "both"
}

Response:
{
  "amendment_id": "amd-12345",
  "status": "pending_review",
  "formatted_amendment": "...",
  "marked_version": "...",
  "summary": "..."
}
```

### Closing Checklist Endpoint
```bash
POST /api/contracts/generate-closing-checklist
Content-Type: multipart/form-data

Request:
{
  "deal_documents": [<file1>, <file2>, ...],
  "deal_type": "m_and_a" | "real_estate" | "financing",
  "target_closing_date": "2024-06-30",
  "parties": ["Buyer", "Seller"]
}

Response:
{
  "checklist_id": "cl-12345",
  "status": "ready",
  "total_tasks": 47,
  "critical_tasks": ["CL-001", "CL-002"],
  "export_formats": ["csv", "json", "asana", "jira"]
}
```

---

## Performance Targets

| Metric | Target |
|--------|--------|
| Extraction Accuracy | 95%+ |
| Date Extraction | 99%+ |
| Risk Detection | 90%+ |
| Comparison Accuracy | 98%+ |
| Amendment Quality | 4.5/5 stars |
| Average Extraction Time | 2 min |
| Average Review Time | 8 min |
| Verification Time | 3 min |
| User Satisfaction | 90%+ |

---

## What's Next?

- See `schema.py` for data structures
- See `agent.yaml` for detailed configuration
- See `README.md` for domain overview
- See agent skills files for domain expertise

---

**Contract Analysis Domain v1.0** — Ready for production use! 🚀
