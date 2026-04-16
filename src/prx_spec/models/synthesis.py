"""Synthesis models — claims, follow-ons, synthesis metadata."""

from __future__ import annotations

import warnings

from pydantic import BaseModel, ConfigDict, Field, model_validator

from prx_spec.claim_types import (
    CLAIM_TYPE_DESCRIPTIONS,
    RECOMMENDED_CLAIM_TYPES,
)


class BasicClaim(BaseModel):
    """A claim extracted at the basic (OSS) tier."""

    model_config = ConfigDict(extra="allow")

    id: str
    content: str
    providers_supporting: list[str] = Field(default_factory=list)
    providers_contradicting: list[str] = Field(default_factory=list)
    category: str | None = None
    claim_type: str | None = Field(
        None,
        description=(
            "Recommended claim type from the PRX taxonomy. "
            "Standard types: " + ", ".join(RECOMMENDED_CLAIM_TYPES) + ". "
            "Custom types should use the 'x-' prefix (e.g. 'x-anecdote')."
        ),
    )

    @model_validator(mode="after")
    def _warn_unknown_claim_type(self) -> "BasicClaim":
        ct = self.claim_type
        if ct is not None and ct not in RECOMMENDED_CLAIM_TYPES and not ct.startswith("x-"):
            warnings.warn(
                f"Unknown claim_type {ct!r}. Consider using one of the recommended types "
                f"({', '.join(RECOMMENDED_CLAIM_TYPES)}) or a custom 'x-' prefixed type.",
                UserWarning,
                stacklevel=2,
            )
        return self


class EnhancedClaim(BasicClaim):
    """A claim extracted at the enhanced (premium) tier. Extends BasicClaim."""

    normalized_content: str | None = None
    confidence: float | None = Field(None, ge=0.0, le=1.0)
    confidence_level: str | None = None
    cluster_id: str | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    qualifiers: list[str] = Field(default_factory=list)
    extraction_metadata: dict | None = None


class ClaimsFile(BaseModel):
    """synthesis/claims.json — container for extracted claims."""

    model_config = ConfigDict(extra="allow")

    extraction_model: str | None = None
    extraction_version: str | None = None
    claims: list[BasicClaim | EnhancedClaim] = Field(default_factory=list)


class FollowOn(BaseModel):
    """A suggested follow-on research query."""

    model_config = ConfigDict(extra="allow")

    query: str
    rationale: str | None = None
    estimated_providers: list[str] = Field(default_factory=list)
    related_claims: list[str] = Field(default_factory=list)


class SynthesisMeta(BaseModel):
    """synthesis/meta.json — synthesis execution metadata. Same shape as ProviderMeta."""

    model_config = ConfigDict(extra="allow")

    provider: str | None = None
    model: str | None = None
    cost_usd: float | None = None
    duration_seconds: float | None = None
    tokens: dict | None = None
    status: str = "completed"
    error: str | None = None
