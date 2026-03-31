"""Attestation models — cryptographic provenance signatures."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Signer(BaseModel):
    """Identifies who signed an attestation."""

    model_config = ConfigDict(extra="allow")

    type: Literal["provider", "platform", "researcher"]
    identity: str
    key_id: str
    public_key_url: str


class Subject(BaseModel):
    """The primary file being attested."""

    model_config = ConfigDict(extra="allow")

    file: str
    sha256: str


class AttestationContext(BaseModel):
    """Additional context about what was attested. Schema varies by attestation type."""

    model_config = ConfigDict(extra="allow")

    provider: str | None = None
    model: str | None = None
    query_sha256: str | None = None
    synthesis_sha256: str | None = None
    input_report_hashes: dict[str, str] | None = None
    input_bundle_sha256: str | None = None
    pipeline_version: str | None = None
    stages_completed: list[str] | None = None
    manifest_sha256: str | None = None
    all_attestation_hashes: list[str] | None = None
    timestamp: datetime | None = None
    additional_files: dict[str, str] | None = None


class Attestation(BaseModel):
    """A single .sig.json attestation file."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    schema_url: str | None = Field(None, alias="$schema")
    version: str = "1.0"
    type: Literal[
        "provider_response", "synthesis", "claim_extraction", "enhancement", "bundle"
    ]
    signer: Signer
    subject: Subject
    context: AttestationContext | None = None
    algorithm: Literal["ed25519"] = "ed25519"
    signature: str | None = None
