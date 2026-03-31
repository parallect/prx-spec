"""Attestation signing and verification using Ed25519."""

from __future__ import annotations

import base64
import hashlib
import json

from nacl.exceptions import BadSignatureError
from nacl.signing import SigningKey, VerifyKey

from prx_spec.errors import AttestationError
from prx_spec.models.attestation_models import Attestation


def canonicalize(attestation: Attestation) -> bytes:
    """Produce canonical JSON bytes for signing (all fields except 'signature', sorted keys)."""
    data = attestation.model_dump(mode="json", exclude_none=True, by_alias=True)
    data.pop("signature", None)
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("utf-8")


def sign_attestation(attestation: Attestation, signing_key: SigningKey) -> Attestation:
    """Sign an attestation and return a new Attestation with the signature field set.

    The input attestation should have signature=None. The canonical JSON of all
    other fields is signed with Ed25519, and the 64-byte signature is base64url-encoded.
    """
    canonical = canonicalize(attestation)
    signed = signing_key.sign(canonical)
    sig_b64 = base64.urlsafe_b64encode(signed.signature).decode("ascii")

    return attestation.model_copy(update={"signature": sig_b64})


def verify_attestation(attestation: Attestation, public_key: VerifyKey) -> bool:
    """Verify an attestation's signature against a public key.

    Returns True if valid, raises AttestationError if invalid.
    """
    if not attestation.signature:
        raise AttestationError("Attestation has no signature to verify")

    canonical = canonicalize(attestation)

    try:
        sig_raw = base64.urlsafe_b64decode(attestation.signature + "==")
    except Exception as e:
        raise AttestationError(f"Invalid signature encoding: {e}") from e

    try:
        public_key.verify(canonical, sig_raw)
        return True
    except BadSignatureError as e:
        raise AttestationError(f"Signature verification failed: {e}") from e


def compute_file_hash(content: bytes) -> str:
    """Compute SHA-256 hash of file content, returned as hex string."""
    return hashlib.sha256(content).hexdigest()
