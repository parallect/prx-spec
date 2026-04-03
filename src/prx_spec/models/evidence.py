"""Evidence models — claim-source graph and claim clusters."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class EvidenceEdge(BaseModel):
    """A single evidence link from a claim to a source."""

    model_config = ConfigDict(extra="allow")

    id: str
    claim_id: str
    source_id: str
    relation: Literal["supports", "contradicts", "mentions", "qualifies"]
    snippet: str | None = None
    relevance_score: float | None = Field(None, ge=0.0, le=1.0)
    discovered_by_provider: str | None = None


class ClaimRelation(BaseModel):
    """A directional relation between two claims."""

    model_config = ConfigDict(extra="allow")

    id: str
    source_claim_id: str
    target_claim_id: str
    relation_type: Literal[
        "supports",
        "contradicts",
        "extends",
        "supersedes",
        "qualifies",
        "retracts",
        "same_as",
        "mentions",
    ]
    confidence: float | None = Field(None, ge=0.0, le=1.0)
    metadata: dict | None = None


class EvidenceGraph(BaseModel):
    """evidence/graph.json — relational graph connecting claims to sources."""

    model_config = ConfigDict(extra="allow")

    version: str = "1.0"
    evidence: list[EvidenceEdge] = Field(default_factory=list)
    claim_relations: list[ClaimRelation] = Field(default_factory=list)
    has_claim_relations: bool = False


class EvidenceCluster(BaseModel):
    """A cluster of semantically aligned claims."""

    model_config = ConfigDict(extra="allow")

    id: str
    label: str
    consensus_level: str | None = None
    claim_ids: list[str] = Field(default_factory=list)
    provider_agreement: dict[str, str] = Field(default_factory=dict)
    contradictions: list[str] = Field(default_factory=list)
    notes: str | None = None


class EvidenceClusters(BaseModel):
    """evidence/clusters.json — aligned claim clusters."""

    model_config = ConfigDict(extra="allow")

    version: str = "1.0"
    clusters: list[EvidenceCluster] = Field(default_factory=list)
