"""Source registry models — deduplicated, quality-classified sources."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Source(BaseModel):
    """A single deduplicated source in the registry."""

    model_config = ConfigDict(extra="allow")

    id: str
    url: str
    url_canonical: str
    canonical_id: str
    title: str | None = None
    domain: str | None = None
    source_type: Literal[
        "web", "academic", "government", "news", "documentation", "social", "other"
    ] = "web"
    quality_tier: Literal["authoritative", "reliable", "mixed", "unverified"] | None = None
    cited_by_providers: list[str] = Field(default_factory=list)
    citation_count: int = 0
    first_seen_provider: str | None = None


class SourcesRegistry(BaseModel):
    """sources/registry.json — deduplicated source list across all providers."""

    model_config = ConfigDict(extra="allow")

    version: str = "1.0"
    sources: list[Source] = Field(default_factory=list)
