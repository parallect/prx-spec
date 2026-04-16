"""prx-spec: Parallect Research eXchange (.prx) format specification and bundle library.

Public API:
    - Models: Manifest, ClaimsFile, SourcesRegistry, EvidenceGraph, Attestation, etc.
    - Bundle: BundleData, read_bundle, write_bundle
    - Validation: validate_archive, validate_bundle, ValidationResult
    - Attestation: generate_keypair, sign_attestation, verify_attestation
"""

from prx_spec.attestation import (
    generate_keypair,
    sign_attestation,
    verify_attestation,
)
from prx_spec.bundle import BundleData, ProviderData, read_bundle, write_bundle
from prx_spec.bundle.validator import ValidationResult, validate_archive, validate_bundle
from prx_spec.disagreement import DisagreementResult, compute_disagreement
from prx_spec.merge import apply_merge, merge_bundles

__version__ = "0.2.0"

__all__ = [
    "BundleData",
    "DisagreementResult",
    "ProviderData",
    "ValidationResult",
    "apply_merge",
    "compute_disagreement",
    "generate_keypair",
    "merge_bundles",
    "read_bundle",
    "sign_attestation",
    "validate_archive",
    "validate_bundle",
    "verify_attestation",
    "write_bundle",
]
