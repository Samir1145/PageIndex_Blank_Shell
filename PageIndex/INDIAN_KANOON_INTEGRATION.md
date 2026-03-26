# Indian Kanoon API Integration

This module provides integration with the Indian Kanoon legal database for case
citation verification using RSA public-private key authentication.

## How Indian Kanoon Authentication Works

Indian Kanoon uses **public-private key cryptography** for authentication:

1. **You generate** an RSA key pair (private + public keys)
2. **You upload** the public key to Indian Kanoon's API services
3. **You keep** the private key secret on your server
4. **You sign** each API request with your private key
5. **Indian Kanoon verifies** the signature using your uploaded public key

This is more secure than simple API tokens because:
- Your private key never leaves your server
- Each request is cryptographically signed
- No shared secrets that could be intercepted

## Setup

### 1. Generate RSA Key Pair

Run the key generator script:

```bash
cd PageIndex
pip install -r requirements.txt  # Ensure pycryptodome is installed
python generate_ik_keys.py
```

This creates:
- `indian_kanoon_private.pem` - **KEEP SECRET** - used to sign requests
- `indian_kanoon_public.pem` - Upload to Indian Kanoon API

### 2. Upload Public Key to Indian Kanoon

1. Log in to https://indiankanoon.org/
2. Navigate to https://api.indiankanoon.org/
3. Find the "Upload Public Key" section
4. Upload the contents of `indian_kanoon_public.pem`

### 3. Configure Private Key

Add the private key path to your `.env` file:

```bash
INDIAN_KANOON_PRIVATE_KEY_PATH=/path/to/indian_kanoon_private.pem
```

Or paste the key content directly (not recommended):

```bash
INDIAN_KANOON_PRIVATE_KEY=-----BEGIN RSA PRIVATE KEY-----
...
-----END RSA PRIVATE KEY-----
```

### 4. Test the Connection

Run the setup helper to verify everything works:

```bash
python pageindex/indian_kanoon_setup.py --test
```

## Request Signing

For authenticated endpoints, you must sign requests with your private key:

```python
from pageindex.ik_signer import IKSigner

# Initialize signer
signer = IKSigner(private_key_path="indian_kanoon_private.pem")

# Sign a request
signature = signer.sign_request(
    method="POST",
    url="/search/",
    payload=b"formInput=Section 420 IPC"
)

# Include signature in request headers
headers = {
    'X-API-Signature': signature,
    'Content-Type': 'application/x-www-form-urlencoded'
}
```

### Basic Citation Verification

```python
from pageindex.indian_kanoon_client import verify_citation

# Verify a single citation
result = verify_citation("AIR 2023 SC 1234")

print(result.status.value)  # 'verified', 'unverified', 'partial', or 'error'
print(result.title)         # Case title
print(result.court)         # Court name
print(result.url)           # URL on Indian Kanoon
```

### Batch Verification

```python
from pageindex.indian_kanoon_client import verify_citations

citations = ["AIR 2023 SC 1234", "2022 SCC 56", "2021 AIR Delhi 789"]
results = verify_citations(citations)

for result in results:
    print(f"{result.citation_text}: {result.status.value}")
```

### Advanced Usage with Client

```python
from pageindex.indian_kanoon_client import IndianKanoonClient

client = IndianKanoonClient()

# Check if API is configured
if client.is_configured():
    # Search for cases
    cases = client.search_cases("Section 420 IPC", maxpages=5)

    # Get specific case details
    details = client.fetch_case_details(docid=12345)

    # Verify a citation
    result = client.verify_citation("AIR 2023 SC 1234")
```

## API Reference

### IndianKanoonClient

The main client class for interacting with Indian Kanoon.

#### Methods

- `is_configured()` -> bool: Check if API token is set
- `verify_citation(citation: str)` -> CitationResult: Verify a single citation
- `verify_citations(citations: List[str])` -> List[CitationResult]: Verify multiple citations
- `search_cases(query: str, maxpages: int = 5)` -> List[Dict]: Search for cases
- `fetch_case_details(docid: int)` -> Optional[Dict]: Get case metadata

### CitationResult

Data class containing verification results:

- `citation_text`: Original citation string
- `status`: VerificationStatus (VERIFIED, UNVERIFIED, PARTIAL, ERROR)
- `docid`: Indian Kanoon document ID
- `title`: Case title
- `court`: Court name
- `publishdate`: Publication date
- `numcites`: Number of citations
- `numcitedby`: Number of citing documents
- `url`: Direct URL to case
- `error_message`: Error description (if status is ERROR)

## Command Line Usage

```bash
# Show setup instructions
python pageindex/indian_kanoon_setup.py

# Test API connection
python pageindex/indian_kanoon_setup.py --test

# Verify a specific citation
python pageindex/indian_kanoon_setup.py --verify "AIR 2023 SC 1234"

# Use a specific token
python pageindex/indian_kanoon_setup.py --test --token your_token_here
```

## Integration with Pipeline

The Indian Kanoon client is designed to be integrated into the adversarial
pipeline's verification stage. When the `CitationAuditor` runs, it can use
this client to verify case citations extracted from submissions.

### Without API Key

If `INDIAN_KANOON_API_KEY` is not set:
- All citations are marked as "unverified"
- The pipeline continues without blocking
- A warning is logged

### With Valid API Key

When the API key is configured:
- Each citation is checked against Indian Kanoon
- Verified citations include metadata
- Unverified citations are flagged for review

## Resources

- **Indian Kanoon Website**: https://indiankanoon.org/
- **API Documentation**: https://api.indiankanoon.org/documentation/
- **IKAPI GitHub**: https://github.com/sushant354/IKAPI
