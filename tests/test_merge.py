"""Tests for merge models and merge logic."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from prx_spec.bundle.data import BundleData, ProviderData
from prx_spec.merge import apply_merge, merge_bundles
from prx_spec.models.evidence import EvidenceEdge, EvidenceGraph
from prx_spec.models.manifest import Manifest, Producer
from prx_spec.models.merge import MergeConflict, MergeResult, MergeStats
from prx_spec.models.provider import ProviderMeta
from prx_spec.models.sources import Source, SourcesRegistry
from prx_spec.models.synthesis import BasicClaim, ClaimsFile, EnhancedClaim


def _ts() -> datetime:
    return datetime(2026, 3, 29, 10, 30, 0, tzinfo=timezone.utc)


def _make_manifest(mid: str, query: str = "Test") -> Manifest:
    return Manifest(
        spec_version="1.0",
        id=mid,
        query=query,
        created_at=_ts(),
        producer=Producer(name="test", version="0.1.0"),
        providers_used=["perplexity"],
        has_synthesis=False,
        has_claims=True,
        has_sources=True,
        has_evidence_graph=True,
        has_follow_ons=False,
    )


@pytest.fixture
def bundle_a() -> BundleData:
    return BundleData(
        manifest=_make_manifest("prx_aaaaaaaa", "Raft consensus"),
        query_md="# Raft consensus\n",
        providers=[ProviderData(name="perplexity", report_md="# Report A\n")],
        claims=ClaimsFile(
            claims=[
                BasicClaim(
                    id="claim_a1",
                    content="Raft achieves comparable performance to Paxos.",
                    providers_supporting=["perplexity"],
                    providers_contradicting=[],
                    category="comparison",
                ),
                BasicClaim(
                    id="claim_a2",
                    content="Leader election in Raft uses randomized timeouts.",
                    providers_supporting=["perplexity"],
                    providers_contradicting=[],
                    category="mechanism",
                ),
            ]
        ),
        sources=SourcesRegistry(
            sources=[
                Source(
                    id="src_a1",
                    url="https://raft.github.io/raft.pdf",
                    url_canonical="https://raft.github.io/raft.pdf",
                    canonical_id="sha256:raft",
                    title="Raft Paper",
                    source_type="academic",
                    cited_by_providers=["perplexity"],
                    citation_count=1,
                ),
            ]
        ),
        evidence_graph=EvidenceGraph(
            evidence=[
                EvidenceEdge(
                    id="ev_a1",
                    claim_id="claim_a1",
                    source_id="src_a1",
                    relation="supports",
                ),
            ]
        ),
    )


@pytest.fixture
def bundle_b() -> BundleData:
    return BundleData(
        manifest=_make_manifest("prx_bbbbbbbb", "Raft consensus"),
        query_md="# Raft consensus\n",
        providers=[ProviderData(name="gemini", report_md="# Report B\n")],
        claims=ClaimsFile(
            claims=[
                BasicClaim(
                    id="claim_b1",
                    # Near-duplicate of claim_a1
                    content="Raft achieves comparable performance to Paxos.",
                    providers_supporting=["gemini"],
                    providers_contradicting=[],
                    category="comparison",
                ),
                BasicClaim(
                    id="claim_b2",
                    content="Paxos has better theoretical fault tolerance.",
                    providers_supporting=["gemini"],
                    providers_contradicting=[],
                    category="fault-tolerance",
                ),
            ]
        ),
        sources=SourcesRegistry(
            sources=[
                Source(
                    id="src_b1",
                    url="https://raft.github.io/raft.pdf",
                    url_canonical="https://raft.github.io/raft.pdf",
                    canonical_id="sha256:raft",  # Same canonical as bundle_a
                    title="Raft Paper",
                    source_type="academic",
                    cited_by_providers=["gemini"],
                    citation_count=1,
                ),
                Source(
                    id="src_b2",
                    url="https://paxos.example.com",
                    url_canonical="https://paxos.example.com",
                    canonical_id="sha256:paxos",
                    title="Paxos Made Simple",
                    source_type="academic",
                    cited_by_providers=["gemini"],
                    citation_count=1,
                ),
            ]
        ),
        evidence_graph=EvidenceGraph(
            evidence=[
                EvidenceEdge(
                    id="ev_b1",
                    claim_id="claim_b1",
                    source_id="src_b1",
                    relation="supports",
                ),
                EvidenceEdge(
                    id="ev_b2",
                    claim_id="claim_b2",
                    source_id="src_b2",
                    relation="supports",
                ),
            ]
        ),
    )


# ---------------------------------------------------------------------------
# Model tests
# ---------------------------------------------------------------------------


class TestMergeModels:
    def test_merge_conflict_creation(self):
        c = MergeConflict(
            claim_a_id="c1",
            claim_a_content="X",
            claim_b_id="c2",
            claim_b_content="Y",
            conflict_type="contradicts",
        )
        assert c.resolution == "unresolved"
        assert c.conflict_type == "contradicts"

    def test_merge_result_creation(self):
        r = MergeResult(
            source_bundle_id="prx_aaaa",
            target_bundle_id="prx_bbbb",
        )
        assert r.merged_claims == []
        assert r.conflicts == []
        assert r.stats.merged_total == 0

    def test_merge_stats_defaults(self):
        s = MergeStats()
        assert s.total_claims_a == 0
        assert s.deduplicated == 0

    def test_merge_conflict_extra_fields(self):
        c = MergeConflict(
            claim_a_id="c1",
            claim_a_content="X",
            claim_b_id="c2",
            claim_b_content="Y",
            conflict_type="overlaps",
            custom_field="allowed",
        )
        assert c.model_dump()["custom_field"] == "allowed"

    def test_merge_result_serialization(self):
        r = MergeResult(
            source_bundle_id="prx_src",
            target_bundle_id="prx_tgt",
            conflicts=[
                MergeConflict(
                    claim_a_id="a",
                    claim_a_content="A says X",
                    claim_b_id="b",
                    claim_b_content="B says Y",
                    conflict_type="contradicts",
                    resolution="pick_a",
                )
            ],
        )
        d = r.model_dump()
        assert len(d["conflicts"]) == 1
        assert d["conflicts"][0]["resolution"] == "pick_a"


# ---------------------------------------------------------------------------
# Merge logic tests
# ---------------------------------------------------------------------------


class TestMergeBundles:
    def test_basic_merge_dedup(self, bundle_a, bundle_b):
        """Identical claims across bundles are deduplicated."""
        result = merge_bundles(bundle_a, bundle_b)
        # claim_a1 and claim_b1 are identical — should dedup
        assert result.stats.deduplicated == 1
        # claim_a1, claim_a2, claim_b2 = 3 unique after dedup
        assert result.stats.merged_total == 3

    def test_source_dedup_by_canonical(self, bundle_a, bundle_b):
        """Sources with same canonical_id are merged."""
        result = merge_bundles(bundle_a, bundle_b)
        # src_a1 and src_b1 share canonical_id "sha256:raft" → merged
        # src_b2 is unique → added
        assert len(result.merged_sources) == 2

    def test_source_providers_merged(self, bundle_a, bundle_b):
        """Merged source combines cited_by_providers."""
        result = merge_bundles(bundle_a, bundle_b)
        raft_source = next(
            s for s in result.merged_sources if s["canonical_id"] == "sha256:raft"
        )
        assert "perplexity" in raft_source["cited_by_providers"]
        assert "gemini" in raft_source["cited_by_providers"]

    def test_evidence_edges_merged(self, bundle_a, bundle_b):
        """All evidence edges are preserved."""
        result = merge_bundles(bundle_a, bundle_b)
        edge_ids = {e["id"] for e in result.new_evidence_edges}
        assert "ev_a1" in edge_ids
        assert "ev_b1" in edge_ids
        assert "ev_b2" in edge_ids

    def test_claim_providers_merged(self, bundle_a, bundle_b):
        """Deduplicated claim gets combined provider lists."""
        result = merge_bundles(bundle_a, bundle_b)
        # Find the merged claim (was claim_a1/claim_b1)
        merged_claim = next(
            c for c in result.merged_claims if c["id"] == "claim_a1"
        )
        assert "perplexity" in merged_claim["providers_supporting"]
        assert "gemini" in merged_claim["providers_supporting"]

    def test_no_claims_bundles(self):
        """Merging bundles with no claims produces empty result."""
        a = BundleData(
            manifest=_make_manifest("prx_aaaaaaaa"),
            query_md="# Q\n",
            providers=[],
        )
        b = BundleData(
            manifest=_make_manifest("prx_bbbbbbbb"),
            query_md="# Q\n",
            providers=[],
        )
        result = merge_bundles(a, b)
        assert result.stats.merged_total == 0
        assert result.stats.deduplicated == 0
        assert len(result.conflicts) == 0

    def test_custom_similarity_threshold(self, bundle_a, bundle_b):
        """Very high threshold means nothing dedup'd."""
        result = merge_bundles(bundle_a, bundle_b, similarity_threshold=1.0)
        # At threshold=1.0, only perfectly identical strings count
        # claim_a1 and claim_b1 ARE identical, so still dedup
        assert result.stats.deduplicated == 1

    def test_conflict_on_contradicting_providers(self):
        """Claims with contradicting providers are flagged as conflicts."""
        a = BundleData(
            manifest=_make_manifest("prx_aaaaaaaa"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(
                claims=[
                    BasicClaim(
                        id="c1",
                        content="X is better than Y.",
                        providers_supporting=["perplexity"],
                        providers_contradicting=[],
                    )
                ]
            ),
        )
        b = BundleData(
            manifest=_make_manifest("prx_bbbbbbbb"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(
                claims=[
                    BasicClaim(
                        id="c2",
                        content="X is better than Y.",
                        providers_supporting=[],
                        providers_contradicting=["perplexity"],
                    )
                ]
            ),
        )
        result = merge_bundles(a, b)
        assert result.stats.deduplicated == 1
        assert len(result.conflicts) == 1
        assert result.conflicts[0].conflict_type == "contradicts"

    def test_merge_bundle_ids(self, bundle_a, bundle_b):
        result = merge_bundles(bundle_a, bundle_b)
        assert result.source_bundle_id == "prx_bbbbbbbb"
        assert result.target_bundle_id == "prx_aaaaaaaa"


class TestApplyMerge:
    def test_apply_merge_updates_bundle(self, bundle_a, bundle_b):
        result = merge_bundles(bundle_a, bundle_b)
        updated = apply_merge(bundle_a, result)
        assert updated.claims is not None
        assert len(updated.claims.claims) == 3
        assert updated.sources is not None
        assert len(updated.sources.sources) == 2
        assert updated.evidence_graph is not None
        assert len(updated.evidence_graph.evidence) == 3

    def test_apply_merge_skips_unresolved_conflicts(self):
        """Unresolved conflicts' incoming claims are skipped."""
        a = BundleData(
            manifest=_make_manifest("prx_aaaaaaaa"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(
                claims=[
                    BasicClaim(
                        id="c1",
                        content="X is better than Y.",
                        providers_supporting=["perplexity"],
                        providers_contradicting=[],
                    )
                ]
            ),
        )
        b = BundleData(
            manifest=_make_manifest("prx_bbbbbbbb"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(
                claims=[
                    BasicClaim(
                        id="c2",
                        content="X is better than Y.",
                        providers_supporting=[],
                        providers_contradicting=["perplexity"],
                    )
                ]
            ),
        )
        result = merge_bundles(a, b)
        assert len(result.conflicts) == 1
        # The conflict's claim_b_id is "c2". In merged_claims the dedup'd
        # claim kept id="c1" (the existing). apply_merge skips claim ids
        # in conflict_ids (i.e. "c2"), so "c1" still passes through.
        updated = apply_merge(a, result)
        assert updated.claims is not None
        claim_ids = [c.id for c in updated.claims.claims]
        # c1 remains (it's the existing claim, not the conflicting incoming one)
        assert "c1" in claim_ids
        # c2 would be skipped if it appeared, but since dedup merged into c1,
        # we get exactly 1 claim
        assert len(claim_ids) == 1


class TestEnhancedClaimMerge:
    def test_enhanced_claim_evidence_ids_merged(self):
        a = BundleData(
            manifest=_make_manifest("prx_aaaaaaaa"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(
                claims=[
                    EnhancedClaim(
                        id="ec1",
                        content="Raft is fast.",
                        normalized_content="raft is fast",
                        providers_supporting=["perplexity"],
                        providers_contradicting=[],
                        confidence=0.9,
                        evidence_ids=["ev1"],
                    )
                ]
            ),
        )
        b = BundleData(
            manifest=_make_manifest("prx_bbbbbbbb"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(
                claims=[
                    EnhancedClaim(
                        id="ec2",
                        content="Raft is fast.",
                        normalized_content="raft is fast",
                        providers_supporting=["gemini"],
                        providers_contradicting=[],
                        confidence=0.85,
                        evidence_ids=["ev2"],
                    )
                ]
            ),
        )
        result = merge_bundles(a, b)
        assert result.stats.deduplicated == 1
        merged_claim = result.merged_claims[0]
        assert "ev1" in merged_claim["evidence_ids"]
        assert "ev2" in merged_claim["evidence_ids"]
        assert "perplexity" in merged_claim["providers_supporting"]
        assert "gemini" in merged_claim["providers_supporting"]


class TestMergePerformance:
    def test_large_merge_completes_fast(self):
        """Merging 500x500 claims should complete in under 5s (was 30s+ before fix)."""
        import hashlib
        import time

        # Generate claims with highly distinct content so only exact dupes match
        claims_a = [
            BasicClaim(
                id=f"ca_{i}",
                content=f"Alpha research finding {hashlib.md5(f'a{i}'.encode()).hexdigest()}: "
                f"The {['quantum', 'neural', 'genetic', 'chemical', 'optical'][i % 5]} "
                f"analysis of {['proteins', 'crystals', 'polymers', 'alloys', 'circuits'][i % 5]} "
                f"reveals property {i * 7} with coefficient {i * 0.31:.2f}.",
                providers_supporting=["perplexity"],
                providers_contradicting=[],
            )
            for i in range(500)
        ]
        claims_b = [
            BasicClaim(
                id=f"cb_{i}",
                content=f"Beta discovery {hashlib.md5(f'b{i}'.encode()).hexdigest()}: "
                f"The {['thermal', 'acoustic', 'magnetic', 'electric', 'nuclear'][i % 5]} "
                f"study of {['galaxies', 'ecosystems', 'molecules', 'isotopes', 'wavelengths'][i % 5]} "
                f"shows metric {i * 13} at threshold {i * 0.47:.2f}.",
                providers_supporting=["gemini"],
                providers_contradicting=[],
            )
            for i in range(500)
        ]
        # Add 50 exact duplicates to verify dedup still works
        for i in range(50):
            claims_b[i] = BasicClaim(
                id=f"cb_dup_{i}",
                content=claims_a[i].content,
                providers_supporting=["gemini"],
                providers_contradicting=[],
            )

        a = BundleData(
            manifest=_make_manifest("prx_aaaaaaaa"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(claims=claims_a),
        )
        b = BundleData(
            manifest=_make_manifest("prx_bbbbbbbb"),
            query_md="# Q\n",
            providers=[],
            claims=ClaimsFile(claims=claims_b),
        )

        start = time.monotonic()
        result = merge_bundles(a, b)
        elapsed = time.monotonic() - start

        assert elapsed < 5.0, f"Merge took {elapsed:.1f}s, expected <5s"
        assert result.stats.deduplicated == 50
        assert result.stats.merged_total == 950  # 500 + 500 - 50 deduped
