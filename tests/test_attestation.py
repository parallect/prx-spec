"""Tests for Ed25519 attestation signing, verification, and key management."""

from __future__ import annotations

from pathlib import Path

import pytest

from prx_spec.attestation.keys import (
    generate_keypair,
    get_key_id,
    load_private_key,
    load_public_key,
)
from prx_spec.attestation.signing import (
    canonicalize,
    compute_file_hash,
    sign_attestation,
    verify_attestation,
)
from prx_spec.errors import AttestationError, KeyManagementError
from prx_spec.models.attestation_models import Attestation, Signer, Subject


def _make_attestation() -> Attestation:
    return Attestation(
        version="1.0",
        type="bundle",
        signer=Signer(
            type="researcher",
            identity="alice@example.com",
            key_id="prx_pub_test12345678",
            public_key_url="https://prxhub.com/api/keys/prx_pub_test12345678",
        ),
        subject=Subject(
            file="manifest.json",
            sha256="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        ),
        algorithm="ed25519",
    )


class TestKeyManagement:
    def test_generate_keypair(self, tmp_path: Path):
        sk, vk, key_id = generate_keypair(key_dir=tmp_path)
        assert key_id.startswith("prx_pub_")
        assert len(key_id) == len("prx_pub_") + 16
        assert (tmp_path / "prx_signing.key").exists()
        assert (tmp_path / "prx_signing.pub").exists()

    def test_generate_refuses_overwrite(self, tmp_path: Path):
        generate_keypair(key_dir=tmp_path)
        with pytest.raises(KeyManagementError, match="already exists"):
            generate_keypair(key_dir=tmp_path)

    def test_load_keys(self, tmp_path: Path):
        sk, vk, _ = generate_keypair(key_dir=tmp_path)
        loaded_sk = load_private_key(key_dir=tmp_path)
        loaded_vk = load_public_key(key_dir=tmp_path)
        assert loaded_sk.encode() == sk.encode()
        assert loaded_vk.encode() == vk.encode()

    def test_load_missing_key_raises(self, tmp_path: Path):
        with pytest.raises(KeyManagementError, match="No signing key"):
            load_private_key(key_dir=tmp_path)

    def test_key_id_deterministic(self, tmp_path: Path):
        _, vk, key_id = generate_keypair(key_dir=tmp_path)
        assert get_key_id(vk) == key_id

    def test_private_key_permissions(self, tmp_path: Path):
        import stat

        generate_keypair(key_dir=tmp_path)
        mode = (tmp_path / "prx_signing.key").stat().st_mode
        assert mode & stat.S_IRWXO == 0  # no other permissions
        assert mode & stat.S_IRWXG == 0  # no group permissions


class TestSigning:
    def test_sign_and_verify(self, tmp_path: Path):
        sk, vk, key_id = generate_keypair(key_dir=tmp_path)
        att = _make_attestation()

        signed = sign_attestation(att, sk)
        assert signed.signature is not None
        assert signed.signature != ""

        # Original should be unchanged
        assert att.signature is None

        # Verify succeeds
        assert verify_attestation(signed, vk) is True

    def test_verify_wrong_key_fails(self, tmp_path: Path):
        key_dir1 = tmp_path / "key1"
        key_dir2 = tmp_path / "key2"
        sk1, _, _ = generate_keypair(key_dir=key_dir1)
        _, vk2, _ = generate_keypair(key_dir=key_dir2)

        att = _make_attestation()
        signed = sign_attestation(att, sk1)

        with pytest.raises(AttestationError, match="verification failed"):
            verify_attestation(signed, vk2)

    def test_verify_tampered_data_fails(self, tmp_path: Path):
        sk, vk, _ = generate_keypair(key_dir=tmp_path)
        att = _make_attestation()
        signed = sign_attestation(att, sk)

        # Tamper with the subject hash
        tampered = signed.model_copy(
            update={"subject": Subject(file="manifest.json", sha256="tampered")}
        )

        with pytest.raises(AttestationError, match="verification failed"):
            verify_attestation(tampered, vk)

    def test_verify_no_signature_raises(self, tmp_path: Path):
        _, vk, _ = generate_keypair(key_dir=tmp_path)
        att = _make_attestation()
        with pytest.raises(AttestationError, match="no signature"):
            verify_attestation(att, vk)

    def test_canonicalize_excludes_signature(self):
        att = _make_attestation()
        att_with_sig = att.model_copy(update={"signature": "fake_sig"})

        canon1 = canonicalize(att)
        canon2 = canonicalize(att_with_sig)
        assert canon1 == canon2

    def test_canonicalize_deterministic(self):
        att = _make_attestation()
        assert canonicalize(att) == canonicalize(att)


class TestFileHash:
    def test_compute_file_hash(self):
        h = compute_file_hash(b"hello world")
        assert len(h) == 64  # SHA-256 hex
        # Known hash for "hello world"
        assert h == "b94d27b9934d3e08a52e52d7da7dabfac484efe37a5380ee9088f7ace2efcde9"

    def test_empty_file_hash(self):
        h = compute_file_hash(b"")
        assert h == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
