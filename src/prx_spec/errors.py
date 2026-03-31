"""Typed exceptions for prx-spec validation and bundle operations."""

from __future__ import annotations


class PRXError(Exception):
    """Base exception for all prx-spec errors."""


class BundleReadError(PRXError):
    """Failed to read or extract a .prx bundle."""


class BundleWriteError(PRXError):
    """Failed to write a .prx bundle."""


class ValidationError(PRXError):
    """Bundle validation failed at a specific level."""

    def __init__(self, level: int, errors: list[str], warnings: list[str] | None = None):
        self.level = level
        self.errors = errors
        self.warnings = warnings or []
        super().__init__(f"L{level} validation failed: {'; '.join(errors)}")


class AttestationError(PRXError):
    """Attestation signing or verification failed."""


class KeyManagementError(PRXError):
    """Key generation, storage, or lookup failed."""
