# Grobid Integration for Legal Adjudication

This directory contains the Grobid integration for parsing PDF documents.

## Grobid Overview

Grobid (https://github.com/grobid/grobid) is a machine learning library for extracting,
parsing and re-structuring raw documents such as PDFs. It uses sequence labeling models
to parse documents and outputs structured data in TEI XML format.

## Setup

### 1. Start Grobid Server

Run Grobid using Docker:

```bash
docker run -t --rm -p 8070:8070 lfoppiano/grobid:0.8.2
```

Or clone and run locally:
```bash
git clone https://github.com/grobid/grobid.git
cd grobid
./gradlew run
```

### 2. Test Connection

```bash
curl http://localhost:8070/api/isalive
```

Expected response: `{"status":"ok"}`

## Usage

### Basic Usage

```python
from pageindex.domains.legal_adjudication.grobid_client import GrobidClient, process_pdf_with_grobid

# Initialize client
client = GrobidClient(server_url="http://localhost:8070")

# Process a PDF
result = client.process_pdf("path/to/document.pdf", service="processFulltextDocument")

# Get structured data
print(result.title)
print(result.authors)
for section in result.sections:
    print(f"{section.title}: {section.text[:100]}")
```

### Quick Function Usage

```python
result = process_pdf_with_grobid(
    "path/to/document.pdf",
    server_url="http://localhost:8070",
    output_format="json"
)
print(json.dumps(result, indent=2))
```

## Services

Grobid provides several services:

| Service | Purpose |
|---------|---------|
| `processFulltextDocument` | Full document parsing (default) |
| `processCitation` | Citation extraction only |
| `processHeader` | Document header extraction |
| `processReferences` | Reference list parsing |

## Output Format

Grobid returns structured JSON (CORD-19-like):

```json
{
  "title": "Document Title",
  "authors": ["Author Name"],
  "date": "2024-01-01",
  "doi": "10.xxxxx/xxxxx",
  "abstract": "Abstract text...",
  "sections": [
    {
      "title": "Section Title",
      "text": "Section content..."
    }
  ],
  "references": [...]
}
```

## Integration with Schema Extraction

The Grobid client is used by the Schema Extractor Agent to:

1. Pre-process PDF samples and extract basic structure
2. Identify sections, paragraphs, and document layout
3. Provide enriched input to the LLM for schema mapping

## Configuration

Set these environment variables:

```bash
# Grobid server URL (default: http://localhost:8070)
GROBID_URL=http://localhost:8070

# Timeout for requests (default: 300 seconds)
GROBID_TIMEOUT=300

# Max retries (default: 3)
GROBID_MAX_RETRIES=3
```

## Troubleshooting

### Server not reachable
- Ensure Grobid is running: `docker ps | grep grobid`
- Check port: `curl http://localhost:8070/api/isalive`

### Processing failures
- Check PDF validity (corrupted PDFs fail silently)
- Increase timeout for large documents
- Reduce concurrent requests if server overloaded
