"""Tests for Pydantic models — construction, validation, serialization."""

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from prx_spec.models.attestation_models import Attestation, Signer, Subject
from prx_spec.models.evidence import ClaimRelation, EvidenceCluster, EvidenceEdge, EvidenceGraph
from prx_spec.models.history import ContinuationEntry
from prx_spec.models.manifest import Manifest, Producer, ProviderBreakdown
from prx_spec.models.provider import Citation, ProviderMeta, TokenUsage
from prx_spec.models.sources import Source, SourcesRegistry
from prx_spec.models.synthesis import BasicClaim, ClaimsFile, EnhancedClaim, FollowOn


class TestManifest:
    def test_valid_manifest(self):
        m = Manifest(
            spec_version="1.0",
            id="prx_a1b2c3d4",
            query="Test query",
            created_at=datetime(2026, 3, 29, tzinfo=timezone.utc),
            producer=Producer(name="test", version="0.1.0"),
            providers_used=["perplexity"],
            has_synthesis=False,
            has_claims=False,
            has_sources=False,
            has_evidence_graph=False,
            has_follow_ons=False,
        )
        assert m.id == "prx_a1b2c3d4"
        assert m.tags == []
        assert m.total_cost_usd is None

    def test_invalid_id_format(self):
        with pytest.raises(ValidationError, match="string_pattern_mismatch"):
            Manifest(
                spec_version="1.0",
                id="bad_id",
                query="Test",
                created_at=datetime.now(timezone.utc),
                producer=Producer(name="test", version="0.1.0"),
                providers_used=["perplexity"],
                has_synthesis=False,
                has_claims=False,
                has_sources=False,
                has_evidence_graph=False,
                has_follow_ons=False,
            )

    def test_empty_providers_rejected(self):
        with pytest.raises(ValidationError):
            Manifest(
                spec_version="1.0",
                id="prx_a1b2c3d4",
                query="Test",
                created_at=datetime.now(timezone.utc),
                producer=Producer(name="test", version="0.1.0"),
                providers_used=[],
                has_synthesis=False,
                has_claims=False,
                has_sources=False,
                has_evidence_graph=False,
                has_follow_ons=False,
            )

    def test_extension_keys_preserved(self):
        m = Manifest.model_validate({
            "spec_version": "1.0",
            "id": "prx_a1b2c3d4",
            "query": "Test",
            "created_at": "2026-03-29T10:00:00Z",
            "producer": {"name": "test", "version": "0.1.0"},
            "providers_used": ["perplexity"],
            "has_synthesis": False,
            "has_claims": False,
            "has_sources": False,
            "has_evidence_graph": False,
            "has_follow_ons": False,
            "x-custom": "hello",
        })
        dumped = m.model_dump()
        assert dumped["x-custom"] == "hello"

    def test_json_round_trip(self):
        m = Manifest(
            spec_version="1.0",
            id="prx_a1b2c3d4",
            query="Test",
            created_at=datetime(2026, 3, 29, tzinfo=timezone.utc),
            producer=Producer(name="test", version="0.1.0"),
            providers_used=["perplexity"],
            has_synthesis=True,
            has_claims=False,
            has_sources=False,
            has_evidence_graph=False,
            has_follow_ons=False,
        )
        json_str = m.model_dump_json()
        m2 = Manifest.model_validate_json(json_str)
        assert m2 == m

    def test_manifest_with_jsonld_context(self):
        from prx_spec.provenance import PRX_JSONLD_CONTEXT

        m = Manifest(
            spec_version="1.0",
            id="prx_a1b2c3d4",
            query="Test",
            created_at=datetime(2026, 3, 29, tzinfo=timezone.utc),
            producer=Producer(name="test", version="0.1.0"),
            providers_used=["perplexity"],
            has_synthesis=False,
            has_claims=False,
            has_sources=False,
            has_evidence_graph=False,
            has_follow_ons=False,
            context=PRX_JSONLD_CONTEXT,
            type_="prov:Entity",
        )
        assert m.context == PRX_JSONLD_CONTEXT
        assert m.type_ == "prov:Entity"
        # Verify alias serialization
        dumped = m.model_dump(by_alias=True, exclude_none=True)
        assert "@context" in dumped
        assert "@type" in dumped
        assert dumped["@type"] == "prov:Entity"

    def test_manifest_without_context_backward_compat(self):
        m = Manifest.model_validate({
            "spec_version": "1.0",
            "id": "prx_a1b2c3d4",
            "query": "Test",
            "created_at": "2026-03-29T10:00:00Z",
            "producer": {"name": "test", "version": "0.1.0"},
            "providers_used": ["perplexity"],
            "has_synthesis": False,
            "has_claims": False,
            "has_sources": False,
            "has_evidence_graph": False,
            "has_follow_ons": False,
        })
        assert m.context is None
        assert m.type_ is None

    def test_manifest_with_at_context_alias(self):
        """Test that @context and @type work via their JSON alias names."""
        m = Manifest.model_validate({
            "@context": {"schema": "https://schema.org/"},
            "@type": "prov:Entity",
            "spec_version": "1.0",
            "id": "prx_a1b2c3d4",
            "query": "Test",
            "created_at": "2026-03-29T10:00:00Z",
            "producer": {"name": "test", "version": "0.1.0"},
            "providers_used": ["perplexity"],
            "has_synthesis": False,
            "has_claims": False,
            "has_sources": False,
            "has_evidence_graph": False,
            "has_follow_ons": False,
        })
        assert m.context == {"schema": "https://schema.org/"}
        assert m.type_ == "prov:Entity"

    def test_default_spec_version_is_1_1(self):
        m = Manifest(
            id="prx_a1b2c3d4",
            query="Test",
            created_at=datetime(2026, 4, 16, tzinfo=timezone.utc),
            producer=Producer(name="parallect.ai", version="0.5.0"),
            providers_used=["perplexity"],
            has_synthesis=False,
            has_claims=False,
            has_sources=False,
            has_evidence_graph=False,
            has_follow_ons=False,
        )
        assert m.spec_version == "1.1"

    def test_spec_1_1_fields_round_trip(self):
        m = Manifest.model_validate({
            "spec_version": "1.1",
            "id": "prx_a1b2c3d4",
            "query": "Test",
            "created_at": "2026-04-16T10:00:00Z",
            "producer": {"name": "parallect.ai", "version": "0.5.0"},
            "parallect_version": "0.5.0",
            "providers_used": ["perplexity", "openai"],
            "provider_breakdown": [
                {"provider": "perplexity", "status": "completed", "duration_seconds": 12.3, "cost_usd": 0.04},
                {"provider": "openai", "status": "completed", "duration_seconds": 8.1, "cost_usd": 0.02},
            ],
            "tier": "XL",
            "budget_tier": "max",
            "research_mode": "methodical",
            "synthesis_mode": "standard",
            "collection_id": "col_9f2a",
            "collection_slug": "ai-safety-reports",
            "has_synthesis": True,
            "has_claims": True,
            "has_sources": True,
            "has_evidence_graph": True,
            "has_follow_ons": False,
            "total_cost_usd": 0.06,
        })
        assert m.tier == "XL"
        assert m.collection_slug == "ai-safety-reports"
        assert len(m.provider_breakdown) == 2
        assert m.provider_breakdown[0].provider == "perplexity"
        assert m.provider_breakdown[0].cost_usd == 0.04
        # Round-trip preserves fields
        dumped = m.model_dump(exclude_none=True)
        assert dumped["collection_id"] == "col_9f2a"
        assert dumped["provider_breakdown"][1]["provider"] == "openai"
        m2 = Manifest.model_validate(dumped)
        assert m2 == m

    def test_spec_1_0_bundle_still_parses(self):
        """Old 1.0 bundles without new fields must continue to parse."""
        m = Manifest.model_validate({
            "spec_version": "1.0",
            "id": "prx_a1b2c3d4",
            "query": "Test",
            "created_at": "2026-03-29T10:00:00Z",
            "producer": {"name": "prx-cli", "version": "0.1.0"},
            "providers_used": ["perplexity"],
            "has_synthesis": False,
            "has_claims": False,
            "has_sources": False,
            "has_evidence_graph": False,
            "has_follow_ons": False,
        })
        assert m.spec_version == "1.0"
        assert m.tier is None
        assert m.collection_id is None
        assert m.provider_breakdown == []


class TestProviderBreakdown:
    def test_minimal(self):
        pb = ProviderBreakdown(provider="perplexity")
        assert pb.status is None
        assert pb.cost_usd is None

    def test_full(self):
        pb = ProviderBreakdown(provider="openai", status="completed", duration_seconds=5.5, cost_usd=0.01)
        assert pb.duration_seconds == 5.5


class TestProviderModels:
    def test_citation(self):
        c = Citation(index=1, url="https://example.com", title="Example")
        assert c.snippet is None

    def test_provider_meta_statuses(self):
        for status in ("completed", "partial", "failed"):
            pm = ProviderMeta(provider="test", status=status)
            assert pm.status == status

    def test_invalid_status_rejected(self):
        with pytest.raises(ValidationError):
            ProviderMeta(provider="test", status="unknown")

    def test_token_usage(self):
        t = TokenUsage(input=100, output=200, total=300)
        assert t.total == 300


class TestSynthesisModels:
    def test_basic_claim(self):
        c = BasicClaim(id="claim_001", content="Test claim")
        assert c.providers_supporting == []
        assert c.category is None
        assert c.claim_type is None

    def test_basic_claim_with_standard_claim_type(self):
        c = BasicClaim(id="claim_001", content="Test claim", claim_type="quantitative_finding")
        assert c.claim_type == "quantitative_finding"

    def test_basic_claim_with_extension_claim_type(self):
        c = BasicClaim(id="claim_001", content="Test claim", claim_type="x-anecdote")
        assert c.claim_type == "x-anecdote"

    def test_basic_claim_with_unknown_claim_type_warns(self):
        with pytest.warns(UserWarning, match="Unknown claim_type"):
            BasicClaim(id="claim_001", content="Test claim", claim_type="not_a_real_type")

    def test_basic_claim_without_claim_type_backward_compat(self):
        c = BasicClaim.model_validate({"id": "claim_001", "content": "Test claim"})
        assert c.claim_type is None
        assert c.category is None

    def test_enhanced_claim_extends_basic(self):
        c = EnhancedClaim(
            id="claim_001",
            content="Test claim",
            confidence=0.85,
            cluster_id="cluster_001",
            evidence_ids=["ev_001"],
        )
        assert c.confidence == 0.85
        assert isinstance(c, BasicClaim)

    def test_confidence_bounds(self):
        with pytest.raises(ValidationError):
            EnhancedClaim(id="c", content="t", confidence=1.5)
        with pytest.raises(ValidationError):
            EnhancedClaim(id="c", content="t", confidence=-0.1)

    def test_claims_file(self):
        cf = ClaimsFile(
            extraction_model="test-model",
            extraction_version="basic-v1",
            claims=[BasicClaim(id="c1", content="claim 1")],
        )
        assert len(cf.claims) == 1

    def test_follow_on(self):
        f = FollowOn(query="Follow up?", rationale="Because.")
        assert f.estimated_providers == []


class TestSourcesModels:
    def test_source_types(self):
        for st in ("web", "academic", "government", "news", "documentation", "social", "other"):
            s = Source(
                id="s1", url="https://x.com", url_canonical="https://x.com",
                canonical_id="sha256:abc", source_type=st,
            )
            assert s.source_type == st

    def test_invalid_source_type(self):
        with pytest.raises(ValidationError):
            Source(
                id="s1", url="https://x.com", url_canonical="https://x.com",
                canonical_id="sha256:abc", source_type="garbage",
            )

    def test_registry(self):
        reg = SourcesRegistry(sources=[])
        assert reg.version == "1.0"


class TestEvidenceModels:
    def test_evidence_edge_relations(self):
        for rel in ("supports", "contradicts", "mentions", "qualifies"):
            e = EvidenceEdge(id="e1", claim_id="c1", source_id="s1", relation=rel)
            assert e.relation == rel

    def test_relevance_score_bounds(self):
        with pytest.raises(ValidationError):
            EvidenceEdge(
                id="e1", claim_id="c1", source_id="s1",
                relation="supports", relevance_score=1.5,
            )

    def test_cluster(self):
        c = EvidenceCluster(id="cl1", label="Topic A", claim_ids=["c1", "c2"])
        assert len(c.claim_ids) == 2

    def test_claim_relation_all_types(self):
        for rel_type in (
            "supports", "contradicts", "extends", "supersedes",
            "qualifies", "retracts", "same_as", "mentions",
        ):
            cr = ClaimRelation(
                id=f"cr_{rel_type}",
                source_claim_id="c1",
                target_claim_id="c2",
                relation_type=rel_type,
            )
            assert cr.relation_type == rel_type
            assert cr.confidence is None
            assert cr.metadata is None

    def test_claim_relation_with_confidence_and_metadata(self):
        cr = ClaimRelation(
            id="cr1",
            source_claim_id="c1",
            target_claim_id="c2",
            relation_type="supports",
            confidence=0.95,
            metadata={"reason": "direct citation"},
        )
        assert cr.confidence == 0.95
        assert cr.metadata == {"reason": "direct citation"}

    def test_claim_relation_confidence_bounds(self):
        with pytest.raises(ValidationError):
            ClaimRelation(
                id="cr1", source_claim_id="c1", target_claim_id="c2",
                relation_type="supports", confidence=1.5,
            )
        with pytest.raises(ValidationError):
            ClaimRelation(
                id="cr1", source_claim_id="c1", target_claim_id="c2",
                relation_type="supports", confidence=-0.1,
            )

    def test_claim_relation_invalid_type_rejected(self):
        with pytest.raises(ValidationError):
            ClaimRelation(
                id="cr1", source_claim_id="c1", target_claim_id="c2",
                relation_type="invalid_relation",
            )

    def test_claim_relation_extra_fields_preserved(self):
        cr = ClaimRelation.model_validate({
            "id": "cr1",
            "source_claim_id": "c1",
            "target_claim_id": "c2",
            "relation_type": "extends",
            "x-custom": "extra",
        })
        dumped = cr.model_dump()
        assert dumped["x-custom"] == "extra"

    def test_evidence_graph_with_claim_relations(self):
        graph = EvidenceGraph(
            evidence=[
                EvidenceEdge(id="e1", claim_id="c1", source_id="s1", relation="supports"),
            ],
            claim_relations=[
                ClaimRelation(
                    id="cr1", source_claim_id="c1", target_claim_id="c2",
                    relation_type="contradicts", confidence=0.8,
                ),
                ClaimRelation(
                    id="cr2", source_claim_id="c2", target_claim_id="c3",
                    relation_type="extends",
                ),
            ],
            has_claim_relations=True,
        )
        assert len(graph.evidence) == 1
        assert len(graph.claim_relations) == 2
        assert graph.has_claim_relations is True

    def test_evidence_graph_without_claim_relations_backward_compat(self):
        graph = EvidenceGraph(
            evidence=[
                EvidenceEdge(id="e1", claim_id="c1", source_id="s1", relation="supports"),
            ],
        )
        assert graph.claim_relations == []
        assert graph.has_claim_relations is False

    def test_evidence_graph_from_dict_without_claim_relations(self):
        graph = EvidenceGraph.model_validate({
            "version": "1.0",
            "evidence": [
                {"id": "e1", "claim_id": "c1", "source_id": "s1", "relation": "supports"},
            ],
        })
        assert graph.claim_relations == []
        assert graph.has_claim_relations is False

    def test_evidence_graph_json_round_trip_with_claim_relations(self):
        graph = EvidenceGraph(
            evidence=[
                EvidenceEdge(id="e1", claim_id="c1", source_id="s1", relation="supports"),
            ],
            claim_relations=[
                ClaimRelation(
                    id="cr1", source_claim_id="c1", target_claim_id="c2",
                    relation_type="same_as", confidence=0.99,
                ),
            ],
            has_claim_relations=True,
        )
        json_str = graph.model_dump_json()
        graph2 = EvidenceGraph.model_validate_json(json_str)
        assert graph2 == graph


class TestHistoryModels:
    def test_continuation(self):
        entry = ContinuationEntry(
            bundle_id="prx_a1b2c3d4",
            query="Test",
            created_at=datetime(2026, 3, 29, tzinfo=timezone.utc),
        )
        assert entry.relationship == "original"


class TestAttestationModels:
    def test_attestation_types(self):
        for att_type in (
            "provider_response", "synthesis", "claim_extraction", "enhancement", "bundle",
        ):
            att = Attestation(
                version="1.0",
                type=att_type,
                signer=Signer(
                    type="platform",
                    identity="parallect.ai",
                    key_id="prx_pub_test1234",
                    public_key_url="https://parallect.ai/.well-known/prx-keys.json",
                ),
                subject=Subject(file="manifest.json", sha256="abc123"),
                algorithm="ed25519",
            )
            assert att.type == att_type
            assert att.signature is None
