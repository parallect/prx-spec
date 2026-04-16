"""JSON-LD @context and W3C PROV-O provenance graph for PRX bundles."""

from __future__ import annotations

from typing import Any

# Future hosted URL for the PRX JSON-LD context
PROV_O_CONTEXT_URL = "https://prx-spec.parallect.ai/context/v1.jsonld"

# The JSON-LD @context object mapping PRX terms to Schema.org + PROV-O URIs
PRX_JSONLD_CONTEXT: dict[str, Any] = {
    "schema": "https://schema.org/",
    "prov": "http://www.w3.org/ns/prov#",
    "prx": "https://prx-spec.parallect.ai/ns/v1#",
    "id": "@id",
    "type": "@type",
    "query": "schema:query",
    "created_at": "prov:generatedAtTime",
    "updated_at": "schema:dateModified",
    "producer": "prov:wasAttributedTo",
    "providers_used": "prx:providersUsed",
    "parent_bundle_id": "prov:wasDerivedFrom",
    "enhanced_by": "prx:enhancedBy",
    "spec_version": "prx:specVersion",
    "has_synthesis": "prx:hasSynthesis",
    "has_claims": "prx:hasClaims",
    "has_sources": "prx:hasSources",
    "has_evidence_graph": "prx:hasEvidenceGraph",
    "has_follow_ons": "prx:hasFollowOns",
    "has_checksums": "prx:hasChecksums",
    "has_attestations": "prx:hasAttestations",
    "total_cost_usd": "prx:totalCostUsd",
    "total_duration_seconds": "prx:totalDurationSeconds",
    "tags": "schema:keywords",
}


def build_provenance_graph(
    manifest: Any,
    providers_meta: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Build a PROV-O compatible JSON-LD graph from a PRX manifest.

    Args:
        manifest: A Manifest model instance.
        providers_meta: Optional list of provider metadata dicts with
            at least ``name`` and optionally ``model`` keys.

    Returns:
        A JSON-LD dict with a ``@graph`` of PROV-O nodes.
    """
    bundle_uri = f"prx:{manifest.id}"
    activity_uri = f"prx:activity/{manifest.id}/research"
    producer_uri = f"prx:agent/{manifest.producer.name}"

    graph_nodes: list[dict[str, Any]] = []

    # 1. Entity — the bundle itself
    entity: dict[str, Any] = {
        "@id": bundle_uri,
        "@type": "prov:Entity",
        "prov:generatedAtTime": manifest.created_at.isoformat(),
        "prov:wasGeneratedBy": {"@id": activity_uri},
        "prov:wasAttributedTo": {"@id": producer_uri},
        "schema:query": manifest.query,
        "prx:specVersion": manifest.spec_version,
    }
    if manifest.parent_bundle_id is not None:
        entity["prov:wasDerivedFrom"] = {"@id": f"prx:{manifest.parent_bundle_id}"}
    graph_nodes.append(entity)

    # 2. Activity — the research run
    activity: dict[str, Any] = {
        "@id": activity_uri,
        "@type": "prov:Activity",
        "prov:wasAssociatedWith": {"@id": producer_uri},
        "prov:used": [{"@id": f"prx:provider/{p}"} for p in manifest.providers_used],
    }
    if manifest.total_duration_seconds is not None:
        activity["prx:durationSeconds"] = manifest.total_duration_seconds
    graph_nodes.append(activity)

    # 3. SoftwareAgent — the producer
    producer_node: dict[str, Any] = {
        "@id": producer_uri,
        "@type": "prov:SoftwareAgent",
        "schema:name": manifest.producer.name,
        "schema:softwareVersion": manifest.producer.version,
    }
    graph_nodes.append(producer_node)

    # 4. SoftwareAgent — each provider
    for provider_name in manifest.providers_used:
        provider_node: dict[str, Any] = {
            "@id": f"prx:provider/{provider_name}",
            "@type": "prov:SoftwareAgent",
            "schema:name": provider_name,
        }
        # Enrich with metadata if available
        if providers_meta:
            for pm in providers_meta:
                if pm.get("name") == provider_name:
                    if pm.get("model"):
                        provider_node["prx:model"] = pm["model"]
                    break
        graph_nodes.append(provider_node)

    # 5. Enhancement activity (if enhanced_by is set)
    if manifest.enhanced_by is not None:
        enhancement_uri = f"prx:activity/{manifest.id}/enhancement"
        enhancement_node: dict[str, Any] = {
            "@id": enhancement_uri,
            "@type": "prov:Activity",
            "prov:wasAssociatedWith": {"@id": f"prx:agent/{manifest.enhanced_by}"},
            "prov:generated": {"@id": bundle_uri},
        }
        graph_nodes.append(enhancement_node)

    return {
        "@context": {
            "schema": "https://schema.org/",
            "prov": "http://www.w3.org/ns/prov#",
            "prx": "https://prx-spec.parallect.ai/ns/v1#",
        },
        "@graph": graph_nodes,
    }
