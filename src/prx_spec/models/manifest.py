"""Manifest model — the root metadata file for a .prx bundle."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Producer(BaseModel):
    """Tool that created the bundle."""

    model_config = ConfigDict(extra="allow")

    name: str
    version: str


class ProviderBreakdown(BaseModel):
    """Per-provider execution summary captured at bundle time."""

    model_config = ConfigDict(extra="allow")

    provider: str
    status: str | None = None
    duration_seconds: float | None = None
    cost_usd: float | None = None


class Manifest(BaseModel):
    """manifest.json — declares what the bundle contains and how it was produced."""

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    context: dict[str, Any] | None = Field(None, alias="@context")
    type_: str | None = Field(None, alias="@type")
    schema_url: str | None = Field(None, alias="$schema")
    spec_version: str = "1.1"
    id: str = Field(..., pattern=r"^prx_[0-9a-f]{8}$")
    query: str
    created_at: datetime
    updated_at: datetime | None = None

    producer: Producer
    parallect_version: str | None = None

    providers_used: list[str] = Field(..., min_length=1)
    provider_breakdown: list[ProviderBreakdown] = Field(default_factory=list)

    has_synthesis: bool
    has_claims: bool
    has_sources: bool
    has_evidence_graph: bool
    has_follow_ons: bool
    has_checksums: bool = False
    has_attestations: bool = False

    total_cost_usd: float | None = None
    total_duration_seconds: float | None = None

    tier: str | None = None
    budget_tier: str | None = None
    research_mode: str | None = None
    synthesis_mode: str | None = None

    collection_id: str | None = None
    collection_slug: str | None = None

    enhanced_by: str | None = None
    parent_bundle_id: str | None = None
    tags: list[str] = Field(default_factory=list)
