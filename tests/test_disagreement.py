"""Tests for disagreement scoring module."""

import pytest

from prx_spec.bundle.data import BundleData
from prx_spec.disagreement import DisagreementResult, compute_disagreement
from prx_spec.models.manifest import Manifest
from prx_spec.models.synthesis import BasicClaim, ClaimsFile


def _make_bundle(claims: list[BasicClaim]) -> BundleData:
    """Create a minimal BundleData with the given claims."""
    return BundleData(
        manifest=Manifest(
            spec_version="1.0",
            id="prx_00000001",
            query="test query",
            created_at="2026-01-01T00:00:00Z",
            producer={"name": "test", "version": "1.0"},
            providers_used=["a", "b", "c"],
            has_synthesis=True,
            has_claims=True,
            has_sources=False,
            has_evidence_graph=False,
            has_follow_ons=False,
        ),
        query_md="test query",
        claims=ClaimsFile(claims=claims),
    )


def _claim(content: str, supporting: list[str], contradicting: list[str] | None = None) -> BasicClaim:
    return BasicClaim(
        id=f"c_{hash(content) % 10000}",
        content=content,
        providers_supporting=supporting,
        providers_contradicting=contradicting or [],
    )


class TestComputeDisagreement:
    def test_happy_path_mixed_claims(self):
        """Bundle with a mix of unique and shared claims."""
        bundle = _make_bundle([
            _claim("Claim shared by a and b", ["a", "b"]),
            _claim("Claim unique to a", ["a"]),
            _claim("Claim unique to b", ["b"]),
            _claim("Claim unique to c", ["c"]),
            _claim("Another shared claim", ["a", "c"]),
        ])
        result = compute_disagreement(bundle)

        assert result.total_claims == 5
        assert result.unique_claims == 3
        assert result.shared_claims == 2
        assert result.divergence_score == 0.6
        assert result.contested_claims == 0

    def test_no_claims(self):
        """Bundle without synthesis produces zero scores."""
        bundle = BundleData(
            manifest=Manifest(
                spec_version="1.0",
                id="prx_00000002",
                query="test",
                created_at="2026-01-01T00:00:00Z",
                producer={"name": "test", "version": "1.0"},
                providers_used=["a"],
                has_synthesis=False,
                has_claims=False,
                has_sources=False,
                has_evidence_graph=False,
                has_follow_ons=False,
            ),
            query_md="test",
            claims=None,
        )
        result = compute_disagreement(bundle)

        assert result.divergence_score == 0.0
        assert result.total_claims == 0
        assert result.key_disagreement is None

    def test_empty_claims_list(self):
        """Bundle with ClaimsFile but empty claims list."""
        bundle = _make_bundle([])
        result = compute_disagreement(bundle)

        assert result.divergence_score == 0.0
        assert result.total_claims == 0

    def test_all_agreement(self):
        """Every claim supported by all providers (zero divergence)."""
        bundle = _make_bundle([
            _claim("Everyone agrees on this", ["a", "b", "c"]),
            _claim("Everyone agrees on that too", ["a", "b", "c"]),
            _claim("And this", ["a", "b"]),
        ])
        result = compute_disagreement(bundle)

        assert result.divergence_score == 0.0
        assert result.unique_claims == 0
        assert result.shared_claims == 3

    def test_maximum_divergence(self):
        """Every claim unique to one provider (100% divergence)."""
        bundle = _make_bundle([
            _claim("Only a found this", ["a"]),
            _claim("Only b found this", ["b"]),
            _claim("Only c found this", ["c"]),
        ])
        result = compute_disagreement(bundle)

        assert result.divergence_score == 1.0
        assert result.unique_claims == 3
        assert result.shared_claims == 0
        assert result.provider_unique_counts == {"a": 1, "b": 1, "c": 1}

    def test_single_claim(self):
        """Bundle with only one claim."""
        bundle = _make_bundle([
            _claim("Single finding", ["a"]),
        ])
        result = compute_disagreement(bundle)

        assert result.total_claims == 1
        assert result.divergence_score == 1.0
        assert result.unique_claims == 1

    def test_empty_providers(self):
        """Claims with no supporters or contradictors."""
        bundle = _make_bundle([
            BasicClaim(id="c1", content="No providers listed"),
        ])
        result = compute_disagreement(bundle)

        assert result.total_claims == 1
        # Claim with 0 providers counts as unique (<=1 provider)
        assert result.unique_claims == 1
        assert result.divergence_score == 1.0

    def test_explicit_contradiction(self):
        """Claims with real contradictions (different providers)."""
        bundle = _make_bundle([
            _claim("Controversial claim", ["a", "b"], contradicting=["c"]),
            _claim("Uncontested claim", ["a", "b"]),
        ])
        result = compute_disagreement(bundle)

        assert result.contested_claims == 1
        assert result.key_disagreement is not None
        assert "a, b" in result.key_disagreement
        assert "c" in result.key_disagreement

    def test_self_contradiction_filtered(self):
        """Same provider in both supporting and contradicting lists is ignored."""
        bundle = _make_bundle([
            BasicClaim(
                id="c1",
                content="Self-contradicting data",
                providers_supporting=["a", "b"],
                providers_contradicting=["a", "b"],
            ),
        ])
        result = compute_disagreement(bundle)

        # Same providers in both lists: real_contradictions = {} - no contest
        assert result.contested_claims == 0

    def test_key_disagreement_uses_top_unique_finder(self):
        """When no contradictions, key_disagreement names the top unique finder."""
        bundle = _make_bundle([
            _claim("Unique to a #1", ["a"]),
            _claim("Unique to a #2", ["a"]),
            _claim("Unique to a #3", ["a"]),
            _claim("Unique to b", ["b"]),
            _claim("Shared", ["a", "b"]),
        ])
        result = compute_disagreement(bundle)

        assert result.key_disagreement is not None
        assert "a found 3 findings" in result.key_disagreement

    def test_result_is_dataclass(self):
        """DisagreementResult is a proper dataclass."""
        bundle = _make_bundle([_claim("test", ["a"])])
        result = compute_disagreement(bundle)

        assert isinstance(result, DisagreementResult)
        assert hasattr(result, "divergence_score")
        assert hasattr(result, "provider_unique_counts")
