# Document Intake Agent — Skills

This agent specializes in extracting key information from IBC documents with a focus on operational efficiency and completeness checks for the verification pipeline.

## Key Skills

### 1. Document Structure Recognition
- Identifies Information Memorandum vs Resolution Plan sections
- Maps section headers to standard IBC categories
- Recognizes table of contents patterns

### 2. Light Extraction Pattern
- Extracts ONLY what is explicitly stated
- Flags gaps for later stages to investigate
- Avoids assumptions or inferences

### 3. Key Section Mapping
**Information Memorandum sections:**
- Corporate Debtor profile and history
- Reasons for insolvency
- Asset and liability details
- Resolution Professional appointment
- Creditor list and claim summaries
- Valuation reports
- Interim resolution plans

**Resolution Plan sections:**
- Resolution Applicant details
- Payment proposals to creditors
- Implementation timeline
- Source of funds
- Management change plan
- Financial projections

### 4. Missing Information Detection
Identifies what's needed for:
- Section 29A eligibility check (applicant background, related parties)
- Regulation 38 compliance (mandatory contents list)
- Financial viability (detailed cash flows, assumptions)
- Section 30 checks (plan vs liquidation comparison)

### 5. Confidence Scoring
- High confidence: Explicitly stated facts
- Medium confidence: Reasonable inferences from context
- Low confidence: Missing or ambiguous information

## Output Focus

This agent's output feeds into:
1. **Eligibility Stage** - Applicant info and related party detection
2. **Compliance Stage** - Mandatory content verification checklist
3. **Financial Stage** - Creditor claims and payment proposals
4. **Final Report** - Gap analysis and missing info

## Workflow Constraints

1. **Speed优先**: This is a pre-screening stage - be quick and thorough
2. **No deep verification**: Don't validate claims - flag for later
3. **Conservative estimates**: Prefer ranges over exact numbers when uncertain
4. **Document-bound**: Stick strictly to document text, no external research
