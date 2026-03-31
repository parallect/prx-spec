"""Shared test fixtures for prx-spec tests."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from prx_spec.bundle.data import BundleData, ProviderData
from prx_spec.models.evidence import (
    EvidenceCluster,
    EvidenceClusters,
    EvidenceEdge,
    EvidenceGraph,
)
from prx_spec.models.manifest import Manifest, Producer
from prx_spec.models.provider import Citation, ProviderMeta, TokenUsage
from prx_spec.models.sources import Source, SourcesRegistry
from prx_spec.models.synthesis import BasicClaim, ClaimsFile, FollowOn, SynthesisMeta


def _ts() -> datetime:
    return datetime(2026, 3, 29, 10, 30, 0, tzinfo=timezone.utc)


@pytest.fixture
def minimal_bundle() -> BundleData:
    """A minimal valid bundle: manifest + query + 1 provider report."""
    return BundleData(
        manifest=Manifest(
            spec_version="1.0",
            id="prx_a1b2c3d4",
            query="What is Raft consensus?",
            created_at=_ts(),
            producer=Producer(name="parallect-oss", version="0.1.0"),
            providers_used=["perplexity"],
            has_synthesis=False,
            has_claims=False,
            has_sources=False,
            has_evidence_graph=False,
            has_follow_ons=False,
        ),
        query_md="# Research Query\n\nWhat is Raft consensus?\n",
        providers=[
            ProviderData(
                name="perplexity",
                report_md="# Raft Consensus\n\nRaft is a consensus algorithm...\n",
            )
        ],
    )


@pytest.fixture
def full_bundle() -> BundleData:
    """A fully populated bundle with all optional sections."""
    return BundleData(
        manifest=Manifest(
            spec_version="1.0",
            id="prx_e5f6a7b8",
            query="Distributed consensus tradeoffs",
            created_at=_ts(),
            producer=Producer(name="parallect-oss", version="0.1.0"),
            providers_used=["perplexity", "gemini"],
            has_synthesis=True,
            has_claims=True,
            has_sources=True,
            has_evidence_graph=True,
            has_follow_ons=True,
            has_attestations=False,
            total_cost_usd=0.42,
            total_duration_seconds=34.7,
            tags=["distributed-systems"],
        ),
        query_md="# Research Query\n\nDistributed consensus tradeoffs\n",
        providers=[
            ProviderData(
                name="perplexity",
                report_md="# Perplexity Report\n\nRaft is...\n",
                citations=[
                    Citation(
                        index=1,
                        url="https://raft.github.io/raft.pdf",
                        title="Raft Paper",
                    )
                ],
                meta=ProviderMeta(
                    provider="perplexity",
                    model="sonar-deep-research",
                    cost_usd=0.15,
                    duration_seconds=12.3,
                    tokens=TokenUsage(input=1250, output=4800, total=6050),
                    status="completed",
                ),
            ),
            ProviderData(
                name="gemini",
                report_md="# Gemini Report\n\nPaxos vs Raft...\n",
                meta=ProviderMeta(
                    provider="gemini",
                    model="gemini-2.0-flash",
                    cost_usd=0.27,
                    duration_seconds=22.4,
                    status="completed",
                ),
            ),
        ],
        synthesis_md="# Synthesis\n\nBoth providers agree that...\n",
        claims=ClaimsFile(
            extraction_model="anthropic/claude-sonnet-4",
            extraction_version="basic-v1",
            claims=[
                BasicClaim(
                    id="claim_001",
                    content="Raft achieves comparable performance to Paxos.",
                    providers_supporting=["perplexity", "gemini"],
                    providers_contradicting=[],
                    category="comparison",
                ),
                BasicClaim(
                    id="claim_002",
                    content="Paxos is harder to implement correctly.",
                    providers_supporting=["perplexity"],
                    providers_contradicting=[],
                    category="implementation",
                ),
            ],
        ),
        follow_ons=[
            FollowOn(
                query="How does PBFT compare?",
                rationale="BFT was mentioned but not compared.",
                related_claims=["claim_001"],
            )
        ],
        synthesis_meta=SynthesisMeta(
            provider="anthropic",
            model="claude-sonnet-4",
            cost_usd=0.05,
            duration_seconds=3.2,
        ),
        sources=SourcesRegistry(
            version="1.0",
            sources=[
                Source(
                    id="src_001",
                    url="https://raft.github.io/raft.pdf",
                    url_canonical="https://raft.github.io/raft.pdf",
                    canonical_id="sha256:abcd1234",
                    title="Raft Paper",
                    source_type="academic",
                    cited_by_providers=["perplexity", "gemini"],
                    citation_count=2,
                    first_seen_provider="perplexity",
                ),
            ],
        ),
        evidence_graph=EvidenceGraph(
            version="1.0",
            evidence=[
                EvidenceEdge(
                    id="ev_001",
                    claim_id="claim_001",
                    source_id="src_001",
                    relation="supports",
                    snippet="Our measurements show comparable performance...",
                ),
            ],
        ),
        evidence_clusters=EvidenceClusters(
            version="1.0",
            clusters=[
                EvidenceCluster(
                    id="cluster_001",
                    label="Raft vs Paxos performance",
                    consensus_level="strong",
                    claim_ids=["claim_001", "claim_002"],
                    provider_agreement={"perplexity": "agree", "gemini": "agree"},
                ),
            ],
        ),
    )
