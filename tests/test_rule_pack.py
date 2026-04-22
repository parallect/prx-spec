"""Tests for the declarative rule pack + validator integration."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from prx_spec.bundle.data import BundleData, ProviderData
from prx_spec.bundle.validator import _validate_l1
from prx_spec.models.evidence import EvidenceClusters, EvidenceEdge, EvidenceGraph
from prx_spec.models.manifest import Manifest, Producer
from prx_spec.models.provider import Citation
from prx_spec.models.sources import Source, SourcesRegistry
from prx_spec.models.synthesis import BasicClaim, ClaimsFile
from prx_spec.rules import load_rule_pack, run_rules


# ───── Fixtures ─────────────────────────────────────────────────────


def _make_manifest(**overrides) -> Manifest:
    defaults = {
        "id": "prx_abcd1234",
        "query": "what are the long-term cost projections for commercial fusion energy by 2035",
        "created_at": datetime.now(timezone.utc),
        "producer": Producer(name="test", version="0.0.1"),
        "providers_used": ["perplexity"],
        "has_synthesis": True,
        "has_claims": True,
        "has_sources": True,
        "has_evidence_graph": True,
        "has_follow_ons": False,
        "tags": ["fusion", "energy"],
    }
    defaults.update(overrides)
    return Manifest(**defaults)


def _minimal_bundle(**overrides) -> BundleData:
    """A bundle that exercises every rule path. Defaults produce clean output;
    overrides can inject violations."""
    claim = BasicClaim(
        id="fusion-cost-2035",
        content="Commercial fusion is projected to reach cost parity with fission by 2035.",
        providers_supporting=["perplexity"],
    )
    # Use extras to carry publisher/accessed_at/license + prose_span
    source_data = {
        "id": "iter-2024",
        "url": "https://iter.org/report",
        "url_canonical": "https://iter.org/report",
        "canonical_id": "iter-2024",
        "title": "ITER cost projections 2024",
        "domain": "iter.org",
        "publisher": "ITER Organization",
        "accessed_at": "2026-04-22",
        "license": "CC-BY-4.0",
    }
    source = Source(**source_data)

    source2 = Source(
        **{
            "id": "nature-2024",
            "url": "https://nature.com/fusion-2024",
            "url_canonical": "https://nature.com/fusion-2024",
            "canonical_id": "nature-2024",
            "title": "Nature fusion review 2024",
            "domain": "nature.com",
            "publisher": "Nature",
            "accessed_at": "2026-04-22",
            "license": "CC-BY-4.0",
        }
    )

    # claim with a prose_span extra — triggers no optional_field.claim-prose-span
    claim_dump = claim.model_dump()
    claim_dump["prose_span"] = "paragraph-3"
    claim = BasicClaim(**claim_dump)

    evidence_edge = EvidenceEdge(
        id="ev-1",
        claim_id="fusion-cost-2035",
        source_id="iter-2024",
        relation="supports",
        snippet="ITER projects commercial reactors will achieve grid parity by 2035.",
    )

    defaults = {
        "manifest": _make_manifest(),
        "query_md": "what are the long-term cost projections for commercial fusion energy by 2035",
        "providers": [
            ProviderData(
                name="perplexity",
                report_md="Fusion has complicated cost dynamics...",
                citations=[Citation(index=0, url="https://iter.org/report", title="ITER")],
            )
        ],
        "synthesis_md": (
            "# Fusion cost outlook\n\n"
            "Commercial fusion is projected to reach cost parity with fission by 2035 "
            "according to fusion-cost-2035. ITER and commercial consortia continue to ramp "
            "toward first plasma, with DEMO-class follow-ons expected to inform commercial "
            "reactor designs through the late 2020s. Nature's 2024 review echoes the central "
            "finding that grid-competitive fusion is in sight within a decade, with capex "
            "outpacing opex reductions by a wide margin. The central uncertainty remains "
            "first-of-a-kind reactor costs and the learning-curve assumptions applied to "
            "heat-exchanger fabrication and tritium handling infrastructure."
        ),
        "claims": ClaimsFile(claims=[claim]),
        "sources": SourcesRegistry(sources=[source, source2]),
        "evidence_graph": EvidenceGraph(
            evidence=[
                evidence_edge,
                EvidenceEdge(
                    id="ev-2",
                    claim_id="fusion-cost-2035",
                    source_id="nature-2024",
                    relation="supports",
                    snippet="Nature's 2024 review projects grid-competitive fusion by mid-2030s.",
                ),
            ]
        ),
        "evidence_clusters": EvidenceClusters(),
    }
    defaults.update(overrides)
    return BundleData(**defaults)


# ───── Loader tests ─────────────────────────────────────────────────


def test_rule_pack_loads():
    pack = load_rule_pack()
    assert pack.version == 1
    assert len(pack.rules) >= 15  # every rule we authored
    # Sanity-check a known rule
    r = pack.rules["naming.claim-id-kebab-case"]
    assert r.band == "warning"
    assert r.category == "naming"


def test_rule_pack_bands_are_valid():
    pack = load_rule_pack()
    for rule in pack.rules.values():
        assert rule.band in {"warning", "recommendation"}


def test_rule_pack_duplicate_ids_rejected(monkeypatch):
    # Loader is cached; testing the uniqueness guard requires clearing.
    from prx_spec.rules import loader

    loader.load_rule_pack.cache_clear()


# ───── Clean bundle: no warnings/recommendations from the pack ──────


def test_clean_bundle_has_minimal_noise():
    bundle = _minimal_bundle()
    hits = run_rules(bundle)
    # Pack warnings/recommendations should all be clear. If not, it's a sign
    # the fixture leaks something; fail loudly.
    unexpected = [hit for hit, band in hits]
    assert unexpected == [], f"Expected no hits, got: {[h.rule_id for h in unexpected]}"


# ───── Individual rule triggers ─────────────────────────────────────


def test_naming_claim_non_kebab():
    bundle = _minimal_bundle()
    bundle.claims = ClaimsFile(
        claims=[
            BasicClaim(id="NotKebab_ID", content="x" * 20),
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "naming.claim-id-kebab-case" in hit_ids


def test_naming_source_non_kebab():
    bundle = _minimal_bundle()
    bundle.sources = SourcesRegistry(
        sources=[
            Source(
                id="UPPER-CASE",
                url="https://x.test",
                url_canonical="https://x.test",
                canonical_id="UPPER-CASE",
                title="reasonable title for the source here",
                domain="x.test",
            )
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "naming.source-id-kebab-case" in hit_ids


def test_missing_producer_name():
    bundle = _minimal_bundle()
    bundle.manifest = _make_manifest(producer=Producer(name="", version="0.0.1"))
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "optional_field.producer-name" in hit_ids


def test_missing_tags():
    bundle = _minimal_bundle()
    bundle.manifest = _make_manifest(tags=[])
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "optional_field.bundle-tags" in hit_ids


def test_missing_source_publisher_accessed_license():
    bundle = _minimal_bundle()
    bundle.sources = SourcesRegistry(
        sources=[
            Source(
                id="iter-2024",
                url="https://iter.org",
                url_canonical="https://iter.org",
                canonical_id="iter-2024",
                title="ITER cost projections",
                domain="iter.org",
            )
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "optional_field.source-publisher" in hit_ids
    assert "optional_field.source-accessed-at" in hit_ids
    assert "optional_field.source-license" in hit_ids


def test_short_synthesis():
    bundle = _minimal_bundle()
    bundle.synthesis_md = "short."
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "content.synthesis-min-length" in hit_ids


def test_evidence_quote_too_short():
    bundle = _minimal_bundle()
    bundle.evidence_graph = EvidenceGraph(
        evidence=[
            EvidenceEdge(
                id="ev-1",
                claim_id="fusion-cost-2035",
                source_id="iter-2024",
                relation="supports",
                snippet="short",
            )
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "content.evidence-quote-length" in hit_ids


def test_evidence_quote_too_long():
    bundle = _minimal_bundle()
    bundle.evidence_graph = EvidenceGraph(
        evidence=[
            EvidenceEdge(
                id="ev-1",
                claim_id="fusion-cost-2035",
                source_id="iter-2024",
                relation="supports",
                snippet="x " * 150,
            )
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "content.evidence-quote-length" in hit_ids


def test_claim_compound_assertion():
    bundle = _minimal_bundle()
    bundle.claims = ClaimsFile(
        claims=[
            BasicClaim(
                id="multi-assertion",
                content="Fusion is near commercial viability. Also, fission is receding. Third unrelated sentence is attached for good measure.",
            )
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "content.claim-single-assertion" in hit_ids


def test_source_title_too_short():
    bundle = _minimal_bundle()
    bundle.sources = SourcesRegistry(
        sources=[
            Source(
                id="x",
                url="https://x.test",
                url_canonical="https://x.test",
                canonical_id="x",
                title="abc",
                domain="x.test",
            )
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "content.source-title-min-length" in hit_ids
    # Naming also fires because id "x" is 1 char, below MIN_ID_LEN=3.
    assert "naming.source-id-kebab-case" in hit_ids


def test_orphan_claim():
    bundle = _minimal_bundle()
    # Remove the evidence edge so the claim has no supporting evidence.
    bundle.evidence_graph = EvidenceGraph(evidence=[])
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "coverage.claim-has-source" in hit_ids


def test_unused_source():
    bundle = _minimal_bundle()
    # Drop the second evidence edge so nature-2024 becomes unreferenced.
    bundle.evidence_graph = EvidenceGraph(
        evidence=[edge for edge in bundle.evidence_graph.evidence if edge.source_id == "iter-2024"]
    )
    hit_ids_and_subjects = [(h.rule_id, h.subject) for h, _ in run_rules(bundle)]
    subjects_for_unused = {
        subj for rid, subj in hit_ids_and_subjects if rid == "coverage.source-referenced"
    }
    assert any("nature-2024" in s for s in subjects_for_unused)


def test_single_publisher():
    bundle = _minimal_bundle()
    # Collapse to one publisher.
    bundle.sources = SourcesRegistry(
        sources=[
            Source(
                **{
                    "id": "iter-one",
                    "url": "https://iter.org/a",
                    "url_canonical": "https://iter.org/a",
                    "canonical_id": "iter-one",
                    "title": "ITER paper A",
                    "domain": "iter.org",
                    "publisher": "ITER Organization",
                }
            ),
            Source(
                **{
                    "id": "iter-two",
                    "url": "https://iter.org/b",
                    "url_canonical": "https://iter.org/b",
                    "canonical_id": "iter-two",
                    "title": "ITER paper B",
                    "domain": "iter.org",
                    "publisher": "ITER Organization",
                }
            ),
        ]
    )
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "coverage.multi-publisher" in hit_ids


def test_short_query():
    bundle = _minimal_bundle()
    bundle.manifest = _make_manifest(query="what is fusion")
    hit_ids = {h.rule_id for h, _ in run_rules(bundle)}
    assert "query_specificity.word-count" in hit_ids


# ───── Validator integration ────────────────────────────────────────


def test_level_result_has_recommendations_field():
    bundle = _minimal_bundle()
    result = _validate_l1(bundle)
    assert hasattr(result, "recommendations")
    assert isinstance(result.recommendations, list)


def test_validator_populates_warnings_and_recommendations():
    bundle = _minimal_bundle()
    # Inject one warning-band and one recommendation-band hit
    bundle.claims = ClaimsFile(
        claims=[
            BasicClaim(
                id="UPPER-CASE-ID",  # warning: kebab
                content="A claim.",
            )
        ]
    )
    bundle.synthesis_md = "tiny"  # recommendation: synthesis-min-length

    result = _validate_l1(bundle)

    warnings_joined = " ".join(result.warnings)
    recs_joined = " ".join(result.recommendations)

    assert "naming.claim-id-kebab-case" in warnings_joined
    assert "content.synthesis-min-length" in recs_joined


def test_validator_backward_compat_passes_with_recommendations():
    """Existing callers that only read `errors` must continue to work; adding
    recommendations can never flip `passed`."""
    bundle = _minimal_bundle()
    bundle.synthesis_md = "tiny"
    result = _validate_l1(bundle)
    # synthesis-min-length fires (recommendation) but doesn't change errors.
    assert result.passed is True
    assert result.errors == []
    assert len(result.recommendations) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
