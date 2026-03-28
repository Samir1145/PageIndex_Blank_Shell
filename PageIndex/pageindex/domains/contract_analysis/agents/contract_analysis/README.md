# Contract Analysis Domain

## Overview

The Contract Analysis domain provides an AI-powered platform for comprehensive contract review, risk assessment, and document management. It combines specialized agents to handle contract extraction, analysis, comparison, and drafting workflows.

## Key Capabilities

### 1. **Extract Key Dates and Deadlines**
Automatically identify and extract all critical dates, renewal periods, compliance deadlines, and important milestones from one or more agreements.

### 2. **Extract Commercial Terms**
Parse and summarize key commercial terms (pricing, payment terms, service levels, warranties) in structured table format.

### 3. **Extract Legal/Structural Terms**
Identify and extract structural terms like governing law, dispute resolution, termination rights, indemnification, liability caps, and confidentiality clauses.

### 4. **Assess Contract Risks**
Perform comprehensive risk analysis with severity ratings (Critical/High/Medium/Low) and AI-generated mitigation suggestions for each identified risk.

### 5. **Compare Documents**
Upload multiple versions or similar agreements to identify substantive differences, inconsistencies, and variations in key terms.

### 6. **Compare With Deal Terms**
Verify that a finalized agreement properly reflects the terms from the original deal sheet (Term Sheet, LOI, MOU, Commitment Letter).

### 7. **Draft From Precedent**
Use a precedent agreement as a template and automatically update it with newly negotiated deal terms from a term sheet or LOI.

### 8. **Generate Closing Checklist**
Create comprehensive transaction closing coordination lists with task assignments, responsible parties, and deadline tracking.

## Agent Architecture

### Core Agents

| Agent | Tier | Purpose |
|-------|------|---------|
| **Extractor** | Fast | Extract dates, clauses, commercial/legal terms from contracts |
| **Risk Assessor** | Balanced | Analyze contracts for risks with severity ratings |
| **Comparator** | Balanced | Compare multiple documents and identify differences |
| **Deal Verifier** | Balanced | Verify agreement reflects deal terms |
| **Drafter** | Powerful | Generate amendments and new agreements from precedent |
| **Closing Specialist** | Fast | Generate closing checklists and task lists |

## Pipeline Architecture

```
                    CONTRACT ANALYSIS PIPELINE

                          ┌─────────────┐
                          │ Input Docs  │
                          └──────┬──────┘
                                 │
                    ┌────────────┼────────────┐
                    │            │            │
              ┌─────▼────┐  ┌────▼────┐  ┌──▼──────┐
              │ Extractor│  │ Risk    │  │Comparator
              │ (Dates,  │  │Assessor │  │(Multi-doc)
              │ Terms)   │  │         │  │
              └─────┬────┘  └────┬────┘  └──┬──────┘
                    │            │         │
              ┌─────▼──────┬─────▼──┐  ┌──▼──────┐
              │Deal        │Risk    │  │Document
              │Verifier    │Report  │  │Diffs
              └─────┬──────┴─────┬──┘  └──┬──────┘
                    │            │       │
              ┌─────▼──────────────▼─┬────▼──────┐
              │  Drafter            │Closing     │
              │  (Amendments,       │Specialist  │
              │  New Agreements)    │(Checklist) │
              └─────┬────────────────┴────┬──────┘
                    │                    │
                    └────────┬───────────┘
                             │
                    ┌────────▼──────────┐
                    │ Consolidated     │
                    │ Report           │
                    └──────────────────┘
```

## Input/Output Specifications

### Input
- **Single Agreement**: One PDF/DOCX/MD contract
- **Multiple Agreements**: 2+ contracts for comparison
- **Deal Terms**: Term sheet, LOI, MOU, Commitment letter
- **Precedent**: Reference agreement for drafting

### Output Formats

#### Extract Dates & Deadlines
```json
{
  "critical_dates": [
    {
      "date": "2025-06-30",
      "description": "Renewal date",
      "clause": "Section 4.2",
      "impact": "Automatic renewal unless notice given"
    }
  ],
  "deadlines": [...],
  "summary": "..."
}
```

#### Extract Terms
```json
{
  "commercial_terms": [
    {
      "term": "Monthly Fee",
      "value": "$50,000",
      "clause": "Section 3.1",
      "conditions": "Starting Month 2"
    }
  ],
  "table": "Formatted markdown table"
}
```

#### Risk Assessment
```json
{
  "risks": [
    {
      "risk_id": "R001",
      "description": "Unlimited liability exposure",
      "severity": "Critical",
      "clause": "Section 8.2",
      "mitigation": "Propose liability cap at 12 months of fees"
    }
  ],
  "risk_summary": "3 Critical, 5 High, 2 Medium",
  "overall_risk_rating": "High"
}
```

#### Document Comparison
```json
{
  "differences": [
    {
      "term": "Indemnification cap",
      "doc1": "Unlimited",
      "doc2": "$1M annual, $3M aggregate",
      "significance": "High",
      "clause_refs": ["v1.0 Section 8.1", "v2.0 Section 8.2"]
    }
  ],
  "summary": "..."
}
```

#### Closing Checklist
```json
{
  "tasks": [
    {
      "task_id": "CL-001",
      "title": "Execute signature pages",
      "responsible_party": "General Counsel",
      "deadline": "2025-07-15",
      "dependencies": ["CL-003"],
      "status": "Not Started"
    }
  ],
  "critical_path": "..."
}
```

## Workflow Definitions

### Workflow 1: Quick Extraction
- **User uploads**: Single contract
- **Agents run**: Extractor (parallel for dates/terms/legal)
- **Output**: JSON with extracted data
- **Time**: 2-3 minutes

### Workflow 2: Full Contract Review
- **User uploads**: Single contract
- **Agents run**: Extractor → Risk Assessor → Drafter (generate amendments)
- **Output**: Extraction + Risk report + Amendment suggestions
- **Time**: 5-10 minutes

### Workflow 3: Deal Verification
- **User uploads**: Final agreement + original term sheet/LOI
- **Agents run**: Extractor → Deal Verifier
- **Output**: Deal term verification report (what matches, what's missing)
- **Time**: 3-5 minutes

### Workflow 4: Multi-Document Comparison
- **User uploads**: 2+ versions of agreement
- **Agents run**: Extractor → Comparator
- **Output**: Side-by-side comparison with identified changes
- **Time**: 3-5 minutes

### Workflow 5: Amendment Generation
- **User uploads**: Agreement + amendment instructions
- **Agents run**: Extractor → Drafter
- **Output**: Well-formatted amendment document
- **Time**: 5 minutes

### Workflow 6: Closing Coordination
- **User uploads**: Deal terms + transaction docs
- **Agents run**: Extractor → Closing Specialist
- **Output**: Closing checklist with tasks, owners, deadlines
- **Time**: 3-5 minutes

## Model Tiers

- **Fast** (Haiku-4.5): Extractor, Closing Specialist
- **Balanced** (Sonnet-4.6): Risk Assessor, Comparator, Deal Verifier
- **Powerful** (Opus-4.6): Drafter (complex amendment generation)

## Key Features

✅ **Multi-document support** — Compare contracts, precedents, deal terms
✅ **Risk quantification** — Severity ratings + mitigation suggestions
✅ **Deal verification** — Check agreement against original terms
✅ **Amendment generation** — Automatic drafting from precedent
✅ **Closing coordination** — Task management for transactions
✅ **Extraction tables** — Structured outputs for easy review
✅ **Full audit trail** — Track changes and approvals

## Use Cases

### In-House Counsel
- Review incoming vendor contracts for risk
- Extract key commercial terms
- Manage closing workflows for acquisitions

### Law Firms
- Contract review for clients
- Risk assessment reports
- Amendment drafting services

### Finance/Business Teams
- Extract payment terms and financial obligations
- Verify deal terms reflect negotiated agreements
- Generate closing checklists for transactions

### M&A Teams
- Compare different offer documents
- Verify term sheet reflected in final agreement
- Generate closing coordination lists

## Domain Extensions

### Future Workflows
- **Clause Library** — Build searchable clause database
- **Contract Generation** — From scratch (not just amendments)
- **Template Recommendation** — Suggest applicable templates
- **Redline Automation** — Generate tracked changes
- **Compliance Mapping** — Map contract clauses to regulations
- **Renewal Management** — Track renewal deadlines, auto-notify

## File Structure

```
contract_analysis/
├── README.md                          (this file)
├── agent.yaml                         (domain config)
├── contract_analysis_pipeline.py      (orchestration)
├── schema.py                          (Pydantic models)
├── skills/
│   ├── extractor_skills.md
│   ├── risk_assessor_skills.md
│   ├── comparator_skills.md
│   ├── deal_verifier_skills.md
│   ├── drafter_skills.md
│   └── closing_specialist_skills.md
└── tasks/
    ├── extract_dates.md
    ├── extract_terms.md
    ├── assess_risks.md
    ├── compare_documents.md
    ├── verify_deal_terms.md
    ├── draft_amendment.md
    └── generate_checklist.md
```

## Getting Started

### 1. Install Domain
```bash
pageindex domain install contract-analysis
```

### 2. Upload Contract
```bash
pageindex contract extract-all agreement.pdf
```

### 3. View Results
```bash
pageindex contract view <contract_id>
```

### 4. Run Full Review
```bash
pageindex contract review --contract agreement.pdf --workflow full
```

## Configuration

See `agent.yaml` for:
- Model tier assignments per agent
- Temperature settings
- Max token limits
- Prompt customization

## API Integration

### Quick Extraction
```bash
POST /api/contracts/extract
{
  "file": <PDF>,
  "extractions": ["dates", "commercial_terms", "legal_terms"]
}
```

### Risk Assessment
```bash
POST /api/contracts/assess-risk
{
  "file": <PDF>
}
```

### Document Comparison
```bash
POST /api/contracts/compare
{
  "files": [<PDF1>, <PDF2>],
  "compare_type": "versions" | "similar"
}
```

---

**Next Steps**: Review `agent.yaml` and `schema.py` to understand the data structures and workflow definitions.
