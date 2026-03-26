"""
Setup helper for Indian Kanoon API integration.

This script helps you get and configure your Indian Kanoon API token.

Steps to get an API token:
1. Go to https://indiankanoon.org/
2. Register for an account or log in
3. Navigate to https://api.indiankanoon.org/
4. Your API token will be displayed there
5. Copy the token and add it to your .env file:
   INDIAN_KANOON_API_KEY=your_token_here

Usage:
    python indian_kanoon_setup.py
    python indian_kanoon_setup.py --test  # Test your token
    python indian_kanoon_setup.py --verify "AIR 2023 SC 1234"  # Verify a citation
"""

import os
import sys
import argparse
from typing import Optional

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def get_api_token_instructions():
    """Print instructions for obtaining an Indian Kanoon API token."""
    print("""
╔══════════════════════════════════════════════════════════════════════════╗
║                    Indian Kanoon API Token Setup                          ║
╠══════════════════════════════════════════════════════════════════════════╣
║                                                                          ║
║  Step 1: Create an account                                               ║
║  ─────────────────────────                                               ║
║  Visit https://indiankanoon.org/ and register for a free account.       ║
║                                                                          ║
║  Step 2: Get your API token                                              ║
║  ────────────────────────────                                            ║
║  1. Log in to your Indian Kanoon account                                 ║
║  2. Visit https://api.indiankanoon.org/                                 ║
║  3. Your API token will be displayed on the page                        ║
║                                                                          ║
║  Step 3: Configure the token                                             ║
║  ────────────────────────────                                            ║
║  Add the token to your .env file:                                       ║
║                                                                          ║
║      INDIAN_KANOON_API_KEY=your_token_here                              ║
║                                                                          ║
║  Or set it as an environment variable:                                  ║
║                                                                          ║
║      export INDIAN_KANOON_API_KEY=your_token_here                       ║
║                                                                          ║
║  Step 4: Verify the setup                                              ║
║  ────────────────────────────                                            ║
║  Run: python indian_kanoon_setup.py --test                               ║
║                                                                          ║
╠══════════════════════════════════════════════════════════════════════════╣
║  API Documentation: https://api.indiankanoon.org/documentation/        ║
╚══════════════════════════════════════════════════════════════════════════╝
""")


def test_api_connection(token: Optional[str] = None) -> bool:
    """
    Test the Indian Kanoon API connection.

    Args:
        token: API token to test. If not provided, reads from environment.

    Returns:
        True if connection successful, False otherwise
    """
    from dotenv import load_dotenv
    load_dotenv()

    token = token or os.environ.get('INDIAN_KANOON_API_KEY')

    if not token or token == 'your_token_here':
        print("❌ Error: INDIAN_KANOON_API_KEY not set or invalid")
        print("\nRun this script without arguments for setup instructions:")
        print("    python indian_kanoon_setup.py")
        return False

    try:
        from pageindex.indian_kanoon_client import IndianKanoonClient

        print("Testing Indian Kanoon API connection...")
        print(f"Using token: {token[:10]}...{token[-5:] if len(token) > 15 else ''}")

        client = IndianKanoonClient(token)

        if not client.is_configured():
            print("❌ Error: Client failed to initialize")
            return False

        # Test with a simple search
        print("\nTesting search API...")
        results = client.search_cases("Supreme Court", maxpages=1)

        if results:
            print(f"✓ Search successful! Found {len(results)} cases")
            if len(results) > 0:
                print(f"\nSample result:")
                print(f"  Title: {results[0].get('title', 'N/A')[:60]}...")
                print(f"  Court: {results[0].get('docsource', 'N/A')}")
                print(f"  Date: {results[0].get('publishdate', 'N/A')}")
            return True
        else:
            print("⚠ Search returned no results - token may be invalid")
            return False

    except Exception as e:
        print(f"❌ Error testing API: {e}")
        return False


def verify_citation(citation: str, token: Optional[str] = None):
    """
    Verify a specific case citation.

    Args:
        citation: Citation to verify (e.g., "AIR 2023 SC 1234")
        token: API token to use. If not provided, reads from environment.
    """
    from dotenv import load_dotenv
    load_dotenv()

    token = token or os.environ.get('INDIAN_KANOON_API_KEY')

    if not token or token == 'your_token_here':
        print("❌ Error: INDIAN_KANOON_API_KEY not set or invalid")
        return

    try:
        from pageindex.indian_kanoon_client import IndianKanoonClient

        client = IndianKanoonClient(token)

        if not client.is_configured():
            print("❌ Error: Client failed to initialize")
            return

        print(f"\nVerifying citation: {citation}")
        print("-" * 60)

        result = client.verify_citation(citation)

        print(f"Status: {result.status.value}")
        print(f"Citation: {result.citation_text}")

        if result.title:
            print(f"Title: {result.title}")
        if result.court:
            print(f"Court: {result.court}")
        if result.publishdate:
            print(f"Date: {result.publishdate}")
        if result.docid:
            print(f"Doc ID: {result.docid}")
            print(f"URL: {result.url}")
        if result.numcites:
            print(f"Citations: {result.numcites}")
        if result.numcitedby:
            print(f"Cited by: {result.numcitedby}")
        if result.error_message:
            print(f"Error: {result.error_message}")

    except Exception as e:
        print(f"❌ Error verifying citation: {e}")


def test_key_generation():
    """Test RSA key generation."""
    from generate_ik_keys import generate_rsa_keys, save_keys

    print("Testing RSA key generation...")
    private_key, public_key = generate_rsa_keys()

    # Save to temp location
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        private_path, public_path = save_keys(private_key, public_key, tmpdir)
        print(f"✓ Keys generated and saved to temp directory")
        print(f"  Private: {private_path}")
        print(f"  Public:  {public_path}")

    print("\n✓ RSA key generation test passed!")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Indian Kanoon API Setup and Testing Tool"
    )
    parser.add_argument(
        '--test',
        action='store_true',
        help='Test API connection with current token'
    )
    parser.add_argument(
        '--verify',
        metavar='CITATION',
        help='Verify a specific case citation (e.g., "AIR 2023 SC 1234")'
    )
    parser.add_argument(
        '--token',
        help='API token to use (overrides environment variable)'
    )
    parser.add_argument(
        '--generate-keys',
        action='store_true',
        help='Generate new RSA key pair'
    )

    args = parser.parse_args()

    if args.test:
        success = test_api_connection(args.token)
        sys.exit(0 if success else 1)
    elif args.verify:
        verify_citation(args.verify, args.token)
    elif args.generate_keys:
        import subprocess
        subprocess.run([sys.executable, "generate_ik_keys.py"])
    else:
        get_api_token_instructions()


if __name__ == '__main__':
    main()
