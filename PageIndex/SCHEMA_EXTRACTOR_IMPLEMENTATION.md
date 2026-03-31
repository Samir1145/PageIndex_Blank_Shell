# Schema Extraction System - Implementation Summary

## Overview
Implemented a complete schema-driven pipeline architecture for PageIndex. Documents are analyzed using Grobid to extract their JSON structure, which then drives the entire pipeline configuration.

## Components Implemented

### 1. Grobid Integration (`pageindex/domains/legal_adjudication/grobid_client.py`)
- **Purpose**: Extract document structure from PDFs using Grobid ML service
- **Features**:
  - TEI XML parsing and conversion to structured JSON
  - Section extraction with hierarchy
  - Retry logic for reliability
  - Batch processing support
- **Usage**:
  ```python
  from pageindex.domains.legal_adjudication.grobid_client import GrobidClient
  client = GrobidClient()
  doc = client.process_pdf("path/to/document.pdf")
  ```

### 2. Schema Extractor Agent (`pageindex/domains/legal_adjudication/agents/schema_extractor/`)
- **Purpose**: Analyze document samples and extract JSON schema
- **Files**:
  - `agent.py` - Main orchestration logic
  - `schema.py` - Pydantic models for validation
  - `skills.md` - Agent expertise documentation
  - `task.md` - Task instructions for LLM

- **Key Functions**:
  - `run_schema_extractor()` - Main extraction function
  - `load_default_schema()` - Load fallback templates
  - `load_all_schemas()` - List all available schemas

- **Features**:
  - Two-phase extraction: Grobid pre-processing → LLM analysis
  - Template-based extraction with confidence scoring
  - Fallback to default schemas when samples fail

### 3. Backend API (`server.py`)

#### Endpoints:

**GET `/api/schema/templates`**
- List all available schema templates
- Returns: `{"templates": {...}, "count": N}`

**GET `/api/schema/templates/<schema_name>`**
- Get a specific schema template
- Returns: `{"schema_name": "...", "structure": {...}}`

**POST `/api/schema/extract`**
- Extract schema from PDF samples
- Request:
  ```json
  {
    "samples": [{"path": "/path/to/sample1.pdf"}],
    "target_schema": "arbitral_award",
    "grobid_url": "http://localhost:8070"
  }
  ```
- Response:
  ```json
  {
    "success": true,
    "schema": {
      "schema_name": "arbitral_award",
      "structure": {...},
      "confidence": 0.85
    },
    "warnings": [],
    "errors": []
  }
  ```

**POST `/api/schema/validate`**
- Validate extracted schema against template
- Returns: `{"valid": true, "differences": [...], "missing_fields": [...]}`

### 4. Frontend UI (`frontend/src/App.jsx`)

#### State Management:
- `schemaExtracting` - Loading state
- `schemaExtractionResults` - Last extraction result
- `schemaReviewOpen` - Modal visibility
- `schemaReviewSamples` - Samples used for extraction

#### Functions:
- `extractSchemaFromSamples()` - Trigger extraction
- `validateSchemaAgainstTemplate()` - Validate against template

#### UI Components:
- **Schema Extraction Modal** (lines 1310-1359)
  - Shows extraction results with confidence scores
  - Displays warnings and errors
  - Provides "Confirm Schema" and "Start Over" actions

#### Styling (`frontend/src/App.css`):
- `.modal-lg`, `.modal-xl` - Modal size classes
- `.schema-review-content` - Schema review layout
- `.schema-status` - Status badges (success/error/pending)
- `.schema-confidence` - Confidence indicator
- `.schema-json` - JSON display with syntax-like formatting

### 5. Docker Configuration

**`docker-compose.yml`**
```yaml
services:
  grobid:
    image: lfoppiano/grobid:0.8.2
    ports:
      - "8070:8070"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8070/api/isalive"]
```

**`.env` Configuration**
```env
GROBID_URL=http://localhost:8070
OLLAMA_API_BASE=http://localhost:11434
```

## Schema Templates Location

Schemas are stored in:
```
PageIndex/pageindex/domains/legal_adjudication/schemas/
```

Each `.json` file represents a document type:
- `arbitral_award.json` - Arbitration awards
- `court_order.json` - Court orders
- `contract.json` - Contracts

## Integration Flow

```
1. User uploads sample PDFs
   ↓
2. Schema Extractor Agent processes samples
   ├─ Grobid extracts structure → TEI XML
   └─ LLM analyzes → JSON schema with confidence
   ↓
3. Human reviews in modal
   ├─ Confirm → Schema persisted
   └─ Reject → Start over
   ↓
4. Pipeline auto-configures based on schema
   └─ All agents know expected structure
```

## Confidence Scoring

| Score | Meaning |
|-------|---------|
| 0.8-1.0 | Field present in 90%+ of samples, consistent format |
| 0.5-0.7 | Field present in 50-90%, moderate variation |
| 0.2-0.5 | Field present in 30-50%, significant variation |
| < 0.2 | Not reliably extractable |

## Testing

### Test Grobid Connection
```bash
curl http://localhost:8070/api/isalive
# Should return: true
```

### Test Schema Extraction
```bash
cd PageIndex
python3 -c "
from pageindex.domains.legal_adjudication.agents.schema_extractor import run_schema_extractor
result = run_schema_extractor(
    model='ollama/qwen3-coder-next:cloud',
    samples=[{'path': 'tests/pdfs/four-lectures.pdf'}],
    grobid_server_url='http://localhost:8070'
)
print(f'Success: {result.success}')
print(f'Confidence: {result.schema.confidence}')
"
```

### Test API Endpoints
```bash
# List schemas
curl http://localhost:8000/api/schema/templates

# Extract schema
curl -X POST http://localhost:8000/api/schema/extract \
  -H "Content-Type: application/json" \
  -d '{"samples": [{"path": "tests/pdfs/four-lectures.pdf"}]}'
```

## Troubleshooting

### Grobid not starting
```bash
# Check if port is in use
lsof -i :8070

# Kill existing process and restart
docker rm -f grobid
docker run -d --name grobid -p 8070:8070 lfoppiano/grobid:0.8.2
```

### Extraction failing
- Check PDF is valid (not corrupted)
- Verify Grobid is running: `curl http://localhost:8070/api/isalive`
- Check logs: `docker logs grobid`

## Future Enhancements

1. **Schema Storage**: Store extracted schemas in database per workspace/case
2. **Version Control**: Track schema versions over time
3. **Collaborative Review**: Multiple users can review/validate schemas
4. **Auto-Tagging**: Automatically tag documents by extracted schema
5. **Schema Comparison**: Compare schemas across multiple document sets
