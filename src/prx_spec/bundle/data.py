"""In-memory representation of a .prx bundle."""

from __future__ import annotations

from dataclasses import dataclass, field

from prx_spec.models.attestation_models import Attestation
from prx_spec.models.evidence import EvidenceClusters, EvidenceGraph
from prx_spec.models.history import Continuations
from prx_spec.models.manifest import Manifest
from prx_spec.models.provider import Citation, ProviderMeta
from prx_spec.models.sources import SourcesRegistry
from prx_spec.models.synthesis import ClaimsFile, FollowOn, SynthesisMeta


@dataclass
class ProviderData:
    """All artifacts for a single provider."""

    name: str
    report_md: str
    citations: list[Citation] | None = None
    meta: ProviderMeta | None = None


@dataclass
class BundleData:
    """Complete in-memory representation of a .prx bundle."""

    manifest: Manifest
    query_md: str
    providers: list[ProviderData] = field(default_factory=list)

    # Optional synthesis
    synthesis_md: str | None = None
    claims: ClaimsFile | None = None
    follow_ons: list[FollowOn] | None = None
    synthesis_meta: SynthesisMeta | None = None

    # Optional sources & evidence
    sources: SourcesRegistry | None = None
    evidence_graph: EvidenceGraph | None = None
    evidence_clusters: EvidenceClusters | None = None

    # Optional history
    continuations: Continuations | None = None

    # Optional attestations
    attestations: dict[str, Attestation] = field(default_factory=dict)

    # Optional checksums
    checksums: dict[str, str] | None = None

    # Optional provenance graph (PROV-O JSON-LD)
    provenance_graph: dict | None = None

    # Plugins (raw bytes keyed by relative path)
    plugins: dict[str, bytes] = field(default_factory=dict)
