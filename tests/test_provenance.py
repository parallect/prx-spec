"""Tests for JSON-LD @context and PROV-O provenance graph."""

from datetime import datetime, timezone

from prx_spec.models.manifest import Manifest, Producer
from prx_spec.provenance import (
    PROV_O_CONTEXT_URL,
    PRX_JSONLD_CONTEXT,
    build_provenance_graph,
)


def _make_manifest(**overrides):
    defaults = dict(
        spec_version="1.0",
        id="prx_a1b2c3d4",
        query="What is Raft consensus?",
        created_at=datetime(2026, 3, 29, 10, 30, 0, tzinfo=timezone.utc),
        producer=Producer(name="parallect-oss", version="0.1.0"),
        providers_used=["perplexity", "gemini"],
        has_synthesis=False,
        has_claims=False,
        has_sources=False,
        has_evidence_graph=False,
        has_follow_ons=False,
    )
    defaults.update(overrides)
    return Manifest(**defaults)


class TestPRXJsonLdContext:
    def test_has_schema_namespace(self):
        assert PRX_JSONLD_CONTEXT["schema"] == "https://schema.org/"

    def test_has_prov_namespace(self):
        assert PRX_JSONLD_CONTEXT["prov"] == "http://www.w3.org/ns/prov#"

    def test_has_prx_namespace(self):
        assert PRX_JSONLD_CONTEXT["prx"].startswith("https://prx-spec.parallect.ai/")

    def test_id_maps_to_jsonld_id(self):
        assert PRX_JSONLD_CONTEXT["id"] == "@id"

    def test_query_maps_to_schema(self):
        assert PRX_JSONLD_CONTEXT["query"] == "schema:query"

    def test_created_at_maps_to_prov(self):
        assert PRX_JSONLD_CONTEXT["created_at"] == "prov:generatedAtTime"

    def test_producer_maps_to_prov(self):
        assert PRX_JSONLD_CONTEXT["producer"] == "prov:wasAttributedTo"

    def test_parent_bundle_id_maps_to_prov(self):
        assert PRX_JSONLD_CONTEXT["parent_bundle_id"] == "prov:wasDerivedFrom"

    def test_providers_used_maps_to_prx(self):
        assert PRX_JSONLD_CONTEXT["providers_used"] == "prx:providersUsed"


class TestContextUrl:
    def test_url_is_well_formed(self):
        assert PROV_O_CONTEXT_URL.startswith("https://")
        assert PROV_O_CONTEXT_URL.endswith(".jsonld")
        assert "prx-spec.parallect.ai" in PROV_O_CONTEXT_URL


class TestBuildProvenanceGraph:
    def test_produces_graph_with_context(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        assert "@context" in graph
        assert "@graph" in graph
        assert "prov" in graph["@context"]
        assert "schema" in graph["@context"]
        assert "prx" in graph["@context"]

    def test_graph_has_entity_node(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        entities = [n for n in graph["@graph"] if n.get("@type") == "prov:Entity"]
        assert len(entities) == 1
        assert entities[0]["@id"] == "prx:prx_a1b2c3d4"

    def test_graph_has_activity_node(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        activities = [n for n in graph["@graph"] if n.get("@type") == "prov:Activity"]
        assert len(activities) >= 1
        research = activities[0]
        assert "prov:wasAssociatedWith" in research

    def test_graph_has_software_agent_for_producer(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        agents = [n for n in graph["@graph"] if n.get("@type") == "prov:SoftwareAgent"]
        producer_agents = [a for a in agents if a["@id"] == "prx:agent/parallect-oss"]
        assert len(producer_agents) == 1
        assert producer_agents[0]["schema:name"] == "parallect-oss"

    def test_graph_has_software_agent_per_provider(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        agents = [n for n in graph["@graph"] if n.get("@type") == "prov:SoftwareAgent"]
        provider_agents = [a for a in agents if a["@id"].startswith("prx:provider/")]
        assert len(provider_agents) == 2
        names = {a["schema:name"] for a in provider_agents}
        assert names == {"perplexity", "gemini"}

    def test_entity_linked_to_activity_via_was_generated_by(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        entity = next(n for n in graph["@graph"] if n.get("@type") == "prov:Entity")
        assert "prov:wasGeneratedBy" in entity
        assert entity["prov:wasGeneratedBy"]["@id"].endswith("/research")

    def test_entity_linked_to_producer_via_was_attributed_to(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        entity = next(n for n in graph["@graph"] if n.get("@type") == "prov:Entity")
        assert entity["prov:wasAttributedTo"]["@id"] == "prx:agent/parallect-oss"

    def test_activity_used_providers(self):
        manifest = _make_manifest()
        graph = build_provenance_graph(manifest)
        activity = next(
            n for n in graph["@graph"]
            if n.get("@type") == "prov:Activity" and n["@id"].endswith("/research")
        )
        used_ids = [u["@id"] for u in activity["prov:used"]]
        assert "prx:provider/perplexity" in used_ids
        assert "prx:provider/gemini" in used_ids

    def test_parent_bundle_creates_was_derived_from(self):
        manifest = _make_manifest(parent_bundle_id="prx_00001111")
        graph = build_provenance_graph(manifest)
        entity = next(n for n in graph["@graph"] if n.get("@type") == "prov:Entity")
        assert "prov:wasDerivedFrom" in entity
        assert entity["prov:wasDerivedFrom"]["@id"] == "prx:prx_00001111"

    def test_no_parent_no_was_derived_from(self):
        manifest = _make_manifest(parent_bundle_id=None)
        graph = build_provenance_graph(manifest)
        entity = next(n for n in graph["@graph"] if n.get("@type") == "prov:Entity")
        assert "prov:wasDerivedFrom" not in entity

    def test_enhanced_by_creates_enhancement_activity(self):
        manifest = _make_manifest(enhanced_by="claude-sonnet")
        graph = build_provenance_graph(manifest)
        activities = [n for n in graph["@graph"] if n.get("@type") == "prov:Activity"]
        enhancement = [a for a in activities if "enhancement" in a["@id"]]
        assert len(enhancement) == 1

    def test_providers_meta_enriches_agents(self):
        manifest = _make_manifest()
        meta = [
            {"name": "perplexity", "model": "sonar-deep-research"},
            {"name": "gemini", "model": "gemini-2.0-flash"},
        ]
        graph = build_provenance_graph(manifest, providers_meta=meta)
        agents = [n for n in graph["@graph"] if n.get("@type") == "prov:SoftwareAgent"]
        perp = next(a for a in agents if a["@id"] == "prx:provider/perplexity")
        assert perp["prx:model"] == "sonar-deep-research"
