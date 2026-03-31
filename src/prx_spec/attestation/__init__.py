"""Ed25519 attestation signing, verification, and key management."""

from prx_spec.attestation.keys import (
    generate_keypair,
    get_key_id,
    load_private_key,
    load_public_key,
)
from prx_spec.attestation.signing import (
    canonicalize,
    sign_attestation,
    verify_attestation,
)

__all__ = [
    "canonicalize",
    "generate_keypair",
    "get_key_id",
    "load_private_key",
    "load_public_key",
    "sign_attestation",
    "verify_attestation",
]
