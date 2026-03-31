"""Merge models for combining two .prx bundles."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MergeConflict(BaseModel):
    """A conflict detected between two claims during merge."""

    model_config = ConfigDict(extra="allow")

    claim_a_id: str
    claim_a_content: str
    claim_b_id: str
    claim_b_content: str
    conflict_type: Literal["contradicts", "supersedes", "overlaps"]
    resolution: Literal[
        "pick_a", "pick_b", "combine", "manual", "unresolved"
    ] = "unresolved"
    notes: str | None = None


class MergeResult(BaseModel):
    """Result of merging two .prx bundles."""

    model_config = ConfigDict(extra="allow")

    source_bundle_id: str
    target_bundle_id: str
    merged_claims: list[dict] = Field(default_factory=list)
    conflicts: list[MergeConflict] = Field(default_factory=list)
    merged_sources: list[dict] = Field(default_factory=list)
    new_evidence_edges: list[dict] = Field(default_factory=list)
    stats: MergeStats = Field(default_factory=lambda: MergeStats())


class MergeStats(BaseModel):
    """Statistics from a merge operation."""

    model_config = ConfigDict(extra="allow")

    total_claims_a: int = 0
    total_claims_b: int = 0
    deduplicated: int = 0
    conflicts_detected: int = 0
    merged_total: int = 0
