"""
RSA Key Pair Generator for Indian Kanoon API Authentication

Indian Kanoon uses public-private key cryptography for API authentication.
This script generates a 2048-bit RSA key pair.

Usage:
    python generate_ik_keys.py

The script will create:
    - indian_kanoon_private.pem  (KEEP SECRET - used to sign requests)
    - indian_kanoon_public.pem   (Upload to Indian Kanoon API)
"""

import os
import sys


def generate_rsa_keys(bits=2048):
    """
    Generate an RSA key pair for Indian Kanoon API authentication.

    Args:
        bits: Key size in bits (default: 2048)

    Returns:
        Tuple of (private_key_pem, public_key_pem)
    """
    try:
        from Crypto.PublicKey import RSA
    except ImportError:
        print("Error: pycryptodome is required.")
        print("Install it with: pip install pycryptodome")
        sys.exit(1)

    print(f"Generating {bits}-bit RSA key pair...")

    # Generate the key pair
    new_key = RSA.generate(bits, e=65537)

    # Export keys in PEM format
    private_key = new_key.export_key("PEM")
    public_key = new_key.publickey().export_key("PEM")

    return private_key, public_key


def save_keys(private_key, public_key, output_dir="."):
    """
    Save the key pair to files.

    Args:
        private_key: Private key in PEM format
        public_key: Public key in PEM format
        output_dir: Directory to save keys (default: current directory)
    """
    private_path = os.path.join(output_dir, "indian_kanoon_private.pem")
    public_path = os.path.join(output_dir, "indian_kanoon_public.pem")

    # Save private key with restricted permissions
    with open(private_path, "wb") as f:
        f.write(private_key)
    os.chmod(private_path, 0o600)  # Owner read/write only

    # Save public key
    with open(public_path, "wb") as f:
        f.write(public_key)
    os.chmod(public_path, 0o644)  # Owner read/write, others read

    return private_path, public_path


def main():
    print("=" * 70)
    print("Indian Kanoon API - RSA Key Pair Generator")
    print("=" * 70)
    print()

    # Generate keys
    private_key, public_key = generate_rsa_keys()

    # Save keys
    private_path, public_path = save_keys(private_key, public_key)

    print()
    print("✓ Key pair generated successfully!")
    print()
    print("=" * 70)
    print("IMPORTANT: Key File Locations")
    print("=" * 70)
    print(f"Private Key: {private_path}")
    print(f"Public Key:  {public_path}")
    print()
    print("=" * 70)
    print("NEXT STEPS")
    print("=" * 70)
    print()
    print("1. UPLOAD PUBLIC KEY")
    print("   - Log in to https://api.indiankanoon.org/")
    print("   - Upload the contents of indian_kanoon_public.pem")
    print("   - Or use the API endpoint to register your public key")
    print()
    print("2. SECURE PRIVATE KEY")
    print("   - Keep indian_kanoon_private.pem SECRET")
    print("   - Store it in a secure location (e.g., .env, AWS Secrets, etc.)")
    print("   - Never commit it to version control")
    print("   - Use it only on your server to sign API requests")
    print()
    print("3. CONFIGURE YOUR APPLICATION")
    print("   - Set the path to your private key in the environment:")
    print("     INDIAN_KANOON_PRIVATE_KEY_PATH=/path/to/indian_kanoon_private.pem")
    print()
    print("=" * 70)
    print()

    # Display key fingerprints (for verification)
    try:
        from Crypto.PublicKey import RSA
        from Crypto.Hash import SHA256

        # Load and display key info
        priv_key_obj = RSA.import_key(private_key)
        pub_key_obj = RSA.import_key(public_key)

        print("Key Details:")
        print(f"  Algorithm: RSA")
        print(f"  Key Size:  {priv_key_obj.size_in_bits()} bits")
        print(f"  Format:    PEM")
        print()

    except Exception:
        pass

    # Show first few lines of each key
    print("Public Key (first 5 lines):")
    print("-" * 40)
    for line in public_key.decode().strip().split('\n')[:5]:
        print(line)
    print("...")
    print()


if __name__ == "__main__":
    main()
