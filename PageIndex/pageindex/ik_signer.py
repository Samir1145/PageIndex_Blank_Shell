"""
Indian Kanoon API Request Signing

Indian Kanoon uses public-private key authentication. After uploading your
public key to their API, you must sign each request with your private key.

Official documentation: https://api.indiankanoon.org/documentation/

The signing method follows the official Indian Kanoon specification:
- Uses PKCS1_v1_5 signing scheme
- SHA256 hash of the message
- Base64-encoded signature

Usage:
    from pageindex.ik_signer import IKSigner

    signer = IKSigner(private_key_path="indian_kanoon_private.pem")

    # Sign a simple message
    message = "GET\n/doc/12345/\n2024-01-01T00:00:00Z\nsha256_hash"
    signature = signer.sign_message_b64(message)

    # Or sign a full request
    signature = signer.sign_request(
        method="POST",
        url="/search/",
        payload=b"formInput=Section 420 IPC"
    )

    # Include signature in request headers
    headers = {
        'Authorization': f'Bearer {signature}'
    }
"""

import os
import base64
import hashlib
import logging
from typing import Optional, Union

logger = logging.getLogger(__name__)


def get_private_key(path: str):
    """
    Load private key from file (as per Indian Kanoon docs).

    Args:
        path: Path to the private key PEM file

    Returns:
        RSA key object
    """
    try:
        from Crypto.PublicKey import RSA
    except ImportError:
        raise ImportError("pycryptodome is required. Install with: pip install pycryptodome")

    with open(path, 'r') as f:
        key = f.read()
    private_key = RSA.importKey(key)
    return private_key


def sign_message(message: Union[str, bytes], private_key) -> bytes:
    """
    Sign a message using PKCS1_v1_5 (Indian Kanoon official method).

    This matches the exact implementation from Indian Kanoon documentation:
    https://api.indiankanoon.org/documentation/

    Args:
        message: The message to sign (string or bytes)
        private_key: RSA private key object

    Returns:
        Raw signature bytes
    """
    try:
        from Crypto.Hash import SHA256
        from Crypto.Signature import PKCS1_v1_5
    except ImportError:
        raise ImportError("pycryptodome is required. Install with: pip install pycryptodome")

    # Convert message to bytes if it's a string
    if isinstance(message, str):
        message = message.encode('utf-8')

    # Create signer and digest (exactly as per Indian Kanoon docs)
    signer = PKCS1_v1_5.new(private_key)
    digest = SHA256.new(message)

    # Sign the digest
    return signer.sign(digest)


class IKSigner:
    """
    Signs requests for Indian Kanoon API using RSA private key.

    Indian Kanoon requires request signing for authentication after you've
    uploaded your public key to their system.
    """

    def __init__(self, private_key_path: Optional[str] = None, private_key_pem: Optional[str] = None):
        """
        Initialize the signer with a private key.

        Args:
            private_key_path: Path to the private key PEM file
            private_key_pem: Private key in PEM format (as string)

        Raises:
            ValueError: If neither private_key_path nor private_key_pem is provided
            FileNotFoundError: If private_key_path doesn't exist
        """
        self._private_key = None
        self._private_key_path = private_key_path

        if private_key_pem:
            self._load_key_from_string(private_key_pem)
        elif private_key_path:
            self._load_key_from_file(private_key_path)
        else:
            # Try to load from environment
            env_path = os.environ.get('INDIAN_KANOON_PRIVATE_KEY_PATH')
            if env_path and os.path.exists(env_path):
                self._load_key_from_file(env_path)
                self._private_key_path = env_path
            else:
                env_pem = os.environ.get('INDIAN_KANOON_PRIVATE_KEY')
                if env_pem:
                    self._load_key_from_string(env_pem)
                else:
                    raise ValueError(
                        "No private key provided. Set private_key_path, private_key_pem, "
                        "or environment variable INDIAN_KANOON_PRIVATE_KEY_PATH"
                    )

    def _load_key_from_file(self, path: str):
        """Load private key from file (caches the key)."""
        try:
            from Crypto.PublicKey import RSA
        except ImportError:
            raise ImportError("pycryptodome is required. Install with: pip install pycryptodome")

        if not os.path.exists(path):
            raise FileNotFoundError(f"Private key file not found: {path}")

        with open(path, 'r') as f:
            key_data = f.read()

        self._private_key = RSA.importKey(key_data)
        logger.info(f"Loaded private key from {path}")

    def _load_key_from_string(self, pem_data: str):
        """Load private key from string."""
        try:
            from Crypto.PublicKey import RSA
        except ImportError:
            raise ImportError("pycryptodome is required. Install with: pip install pycryptodome")

        self._private_key = RSA.importKey(pem_data)
        logger.info("Loaded private key from string")

    def is_configured(self) -> bool:
        """Check if signer has a valid private key loaded."""
        return self._private_key is not None

    def sign(self, message: Union[str, bytes]) -> bytes:
        """
        Sign a message using the official Indian Kanoon method.

        Args:
            message: The message to sign

        Returns:
            Raw signature bytes
        """
        if not self._private_key:
            raise RuntimeError("Private key not loaded")
        return sign_message(message, self._private_key)

    def sign_b64(self, message: Union[str, bytes]) -> str:
        """
        Sign a message and return base64-encoded signature.

        Args:
            message: The message to sign

        Returns:
            Base64-encoded signature string
        """
        signature = self.sign(message)
        return base64.b64encode(signature).decode('utf-8')

    def sign_request(
        self,
        method: str,
        url: str,
        payload: Optional[bytes] = None,
        timestamp: Optional[str] = None
    ) -> str:
        """
        Sign an API request for Indian Kanoon.

        Args:
            method: HTTP method (GET, POST, etc.)
            url: API endpoint path (e.g., "/search/")
            payload: Request body as bytes (for POST/PUT requests)
            timestamp: Optional timestamp string (defaults to current time)

        Returns:
            Base64-encoded signature string

        Raises:
            RuntimeError: If private key not loaded
        """
        if not self._private_key:
            raise RuntimeError("Private key not loaded")

        # Build the string to sign
        # Format: METHOD + "\n" + URL + "\n" + TIMESTAMP + "\n" + SHA256(payload)
        if timestamp is None:
            from datetime import datetime, timezone
            timestamp = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

        if payload is None:
            payload = b''

        payload_hash = hashlib.sha256(payload).hexdigest()

        string_to_sign = f"{method.upper()}\n{url}\n{timestamp}\n{payload_hash}"

        # Sign using the official PKCS1_v1_5 method
        return self.sign_b64(string_to_sign)

    def verify_signature(
        self,
        message: Union[str, bytes],
        signature_b64: str,
        public_key_pem: str
    ) -> bool:
        """
        Verify a signature (useful for testing).

        Args:
            message: Original message that was signed
            signature_b64: Base64-encoded signature
            public_key_pem: Public key in PEM format

        Returns:
            True if signature is valid
        """
        try:
            from Crypto.PublicKey import RSA
            from Crypto.Hash import SHA256
            from Crypto.Signature import PKCS1_v1_5
        except ImportError:
            raise ImportError("pycryptodome is required. Install with: pip install pycryptodome")

        # Convert message to bytes if it's a string
        if isinstance(message, str):
            message = message.encode('utf-8')

        # Load public key
        public_key = RSA.importKey(public_key_pem)

        # Create verifier
        verifier = PKCS1_v1_5.new(public_key)
        digest = SHA256.new(message)
        signature = base64.b64decode(signature_b64)

        try:
            verifier.verify(digest, signature)
            return True
        except (ValueError, TypeError):
            return False


def get_default_signer() -> Optional[IKSigner]:
    """
    Get a signer instance using environment configuration.

    Returns:
        IKSigner instance or None if not configured
    """
    try:
        return IKSigner()
    except (ValueError, FileNotFoundError) as e:
        logger.warning(f"IKSigner not configured: {e}")
        return None


# Example usage for Indian Kanoon API
if __name__ == "__main__":
    import sys

    # Check if keys exist
    private_key_path = "indian_kanoon_private.pem"
    public_key_path = "indian_kanoon_public.pem"

    if not os.path.exists(private_key_path):
        print(f"Error: Private key not found at {private_key_path}")
        print("Run: python generate_ik_keys.py")
        sys.exit(1)

    print("=" * 60)
    print("Indian Kanoon API - Signature Test")
    print("=" * 60)
    print()

    # Load private key
    private_key = get_private_key(private_key_path)

    # Example message (as per Indian Kanoon docs)
    message = "POST\n/search/\n2024-01-15T10:30:00Z\nabc123hash"
    print(f"Message to sign:\n{message}")
    print()

    # Sign the message (official method)
    signature = sign_message(message, private_key)
    signature_b64 = base64.b64encode(signature).decode('utf-8')

    print(f"Signature (base64): {signature_b64[:50]}...")
    print()

    # If public key exists, verify the signature
    if os.path.exists(public_key_path):
        with open(public_key_path, 'r') as f:
            public_key_pem = f.read()

        # Create signer and verify
        signer = IKSigner(private_key_path=private_key_path)
        is_valid = signer.verify_signature(message, signature_b64, public_key_pem)
        print(f"Signature verification: {'✓ Valid' if is_valid else '✗ Invalid'}")
        print()

    # Test full request signing
    print("=" * 60)
    print("Full Request Signing Test")
    print("=" * 60)

    signer = IKSigner(private_key_path=private_key_path)

    method = "POST"
    url = "/search/"
    payload = b"formInput=Section 420 IPC"

    request_sig = signer.sign_request(method, url, payload)

    print(f"Method:    {method}")
    print(f"URL:       {url}")
    print(f"Payload:   {payload}")
    print(f"Signature: {request_sig[:50]}...")
    print()
    print("Include this signature in the Authorization header")
