# Grobid Setup for PageIndex

## Overview

Grobid is a machine learning software for extracting information from scholarly documents. It parses PDFs into TEI XML, which PageIndex uses for schema extraction.

## Prerequisites

- Docker installed on your machine
- Docker Compose (optional, for multi-service setup)

## Quick Start

### Option 1: Single Container (Recommended)

```bash
docker run -d --name grobid -p 8070:8070 lfoppiano/grobid:0.8.2
```

### Option 2: With Docker Compose

If you have `docker-compose.yml` configured in the PageIndex directory:

```bash
cd PageIndex
docker-compose up -d grobid
```

## Configuration

The Grobid client is configured to connect to `http://localhost:8070` by default.

To customize the URL, set the `GROBID_URL` environment variable:

```bash
export GROBID_URL=http://localhost:8070
```

Or in `.env`:

```
GROBID_URL=http://localhost:8070
```

## Verifying Installation

### Check Grobid is running:

```bash
curl http://localhost:8070/api/isalive
# Should return: true
```

### Test with a PDF:

```bash
python3 -c "
from pageindex.domains.legal_adjudication.grobid_client import GrobidClient

client = GrobidClient()
result = client.process_pdf('/path/to/your/document.pdf')
print(f'Success: {result is not None}')
print(f'Sections: {len(result.sections) if result else 0}')
"
```

## Available Grobid Services

| Service | Purpose |
|---------|---------|
| `processHeaderDocument` | Extract bibliographic header info |
| `processFulltextDocument` | Extract full document structure |
| `processCitation` | Extract citations |
| `processDate` | Extract dates |
| `processAffiliations` | Extract institutional affiliations |

## Troubleshooting

### Grobid not responding

1. Check if container is running:
   ```bash
   docker ps | grep grobid
   ```

2. Restart the container:
   ```bash
   docker restart grobid
   ```

3. Check logs:
   ```bash
   docker logs grobid
   ```

### PDF processing fails

- Ensure the PDF is valid and not corrupted
- Scanned PDFs may need OCR before Grobid processing
- Try a different PDF to verify the issue

### Resource limits

Grobid uses ~2-4GB RAM. If running into memory issues:

```bash
docker run -d --name grobid -p 8070:8070 \
  --memory=4g \
  --memory-swap=4g \
  lfoppiano/grobid:0.8.2
```

## API Documentation

Grobid REST API: https://grobid.readthedocs.io/en/latest/grobid-api/

## Citation

If you use Grobid in your research, please cite:

> Lopez, P. (2020). GROBID: A machine learning software for extracting information from scholarly documents. *Quantitative Science Studies*.
