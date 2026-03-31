"""Ed25519 key generation, storage, and loading."""

from __future__ import annotations

import os
import stat
from pathlib import Path

from nacl.signing import SigningKey, VerifyKey

from prx_spec.errors import KeyManagementError

DEFAULT_KEY_DIR = Path.home() / ".config" / "parallect" / "keys"
PRIVATE_KEY_NAME = "prx_signing.key"
PUBLIC_KEY_NAME = "prx_signing.pub"


def get_key_id(public_key: VerifyKey) -> str:
    """Derive a key ID from a public key: prx_pub_ + first 16 hex chars."""
    return "prx_pub_" + public_key.encode().hex()[:16]


def generate_keypair(
    key_dir: Path | None = None,
) -> tuple[SigningKey, VerifyKey, str]:
    """Generate a new Ed25519 keypair and persist to disk.

    Returns (signing_key, verify_key, key_id).
    Private key file is chmod 0600.
    """
    key_dir = key_dir or DEFAULT_KEY_DIR
    key_dir.mkdir(parents=True, exist_ok=True)

    private_path = key_dir / PRIVATE_KEY_NAME
    public_path = key_dir / PUBLIC_KEY_NAME

    if private_path.exists():
        raise KeyManagementError(
            f"Key already exists at {private_path}. Remove it first to generate a new one."
        )

    signing_key = SigningKey.generate()
    verify_key = signing_key.verify_key

    # Write private key (restricted permissions)
    private_path.write_bytes(signing_key.encode())
    os.chmod(private_path, stat.S_IRUSR | stat.S_IWUSR)  # 0600

    # Write public key
    public_path.write_bytes(verify_key.encode())

    return signing_key, verify_key, get_key_id(verify_key)


def load_private_key(key_dir: Path | None = None) -> SigningKey:
    """Load the private signing key from disk."""
    key_dir = key_dir or DEFAULT_KEY_DIR
    private_path = key_dir / PRIVATE_KEY_NAME

    if not private_path.exists():
        raise KeyManagementError(
            f"No signing key found at {private_path}. Run key generation first."
        )

    return SigningKey(private_path.read_bytes())


def load_public_key(key_dir: Path | None = None) -> VerifyKey:
    """Load the public verification key from disk."""
    key_dir = key_dir or DEFAULT_KEY_DIR
    public_path = key_dir / PUBLIC_KEY_NAME

    if not public_path.exists():
        raise KeyManagementError(
            f"No public key found at {public_path}. Run key generation first."
        )

    return VerifyKey(public_path.read_bytes())
