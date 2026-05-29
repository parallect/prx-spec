"""Read a .prx (tar.gz) archive into a BundleData."""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

from pydantic import TypeAdapter

from prx_spec.bundle.data import BundleData, ProviderData
from prx_spec.errors import BundleReadError
from prx_spec.models.attestation_models import Attestation
from prx_spec.models.evidence import EvidenceClusters, EvidenceGraph
from prx_spec.models.history import Continuations
from prx_spec.models.manifest import Manifest
from prx_spec.models.provider import Citation, ProviderMeta
from prx_spec.models.sources import SourcesRegistry
from prx_spec.models.synthesis import ClaimsFile, FollowOn, SynthesisMeta

_follow_ons_adapter = TypeAdapter(list[FollowOn])
_citations_adapter = TypeAdapter(list[Citation])

# Decompression-bomb guards (CWE-409/400): .prx bundles are parsed from
# untrusted sources, so cap member count and decompressed size before reading.
_MAX_ARCHIVE_MEMBERS = 10_000
_MAX_MEMBER_BYTES = 256 * 1024 * 1024  # 256 MB per file
_MAX_TOTAL_BYTES = 512 * 1024 * 1024  # 512 MB total decompressed


def read_bundle(path: Path | str) -> BundleData:
    """Read a .prx archive and return a BundleData.

    Raises BundleReadError for malformed or unreadable archives.
    """
    path = Path(path)

    try:
        with tarfile.open(path, "r:gz") as tar:
            # Collect all members and their content, keyed by path relative to root dir
            files: dict[str, bytes] = {}
            root_dir: str | None = None

            members = tar.getmembers()
            if len(members) > _MAX_ARCHIVE_MEMBERS:
                raise BundleReadError(
                    f"Archive has too many members ({len(members)} > {_MAX_ARCHIVE_MEMBERS})"
                )
            total_bytes = 0
            for member in members:
                if member.isfile():
                    if member.size > _MAX_MEMBER_BYTES:
                        raise BundleReadError(
                            f"Archive member {member.name!r} exceeds the size limit "
                            f"({member.size} > {_MAX_MEMBER_BYTES} bytes)"
                        )
                    total_bytes += member.size
                    if total_bytes > _MAX_TOTAL_BYTES:
                        raise BundleReadError(
                            f"Archive decompressed size exceeds the limit "
                            f"({_MAX_TOTAL_BYTES} bytes)"
                        )
                    parts = member.name.split("/", 1)
                    if root_dir is None:
                        root_dir = parts[0]
                    rel_path = parts[1] if len(parts) > 1 else parts[0]
                    f = tar.extractfile(member)
                    if f is not None:
                        files[rel_path] = f.read()

            if root_dir is None:
                raise BundleReadError("Archive is empty")

            return _parse_files(files)
    except tarfile.TarError as e:
        raise BundleReadError(f"Not a valid gzipped tar archive: {e}") from e
    except BundleReadError:
        raise
    except Exception as e:
        raise BundleReadError(f"Failed to read bundle: {e}") from e


def _read_json(files: dict[str, bytes], key: str) -> dict | list | None:
    """Read and parse a JSON file from the file map, or None if absent."""
    raw = files.get(key)
    if raw is None:
        return None
    return json.loads(raw)


def _read_text(files: dict[str, bytes], key: str) -> str | None:
    """Read a text file from the file map, or None if absent."""
    raw = files.get(key)
    if raw is None:
        return None
    return raw.decode("utf-8")


def _parse_files(files: dict[str, bytes]) -> BundleData:
    """Parse extracted file map into BundleData."""
    # Required: manifest.json
    manifest_data = _read_json(files, "manifest.json")
    if manifest_data is None:
        raise BundleReadError("Missing required manifest.json")
    manifest = Manifest.model_validate(manifest_data)

    # Required: query.md
    query_md = _read_text(files, "query.md")
    if query_md is None:
        raise BundleReadError("Missing required query.md")

    # Providers
    provider_names: set[str] = set()
    for key in files:
        if key.startswith("providers/") and key.endswith("/report.md"):
            parts = key.split("/")
            if len(parts) == 3:
                provider_names.add(parts[1])

    providers: list[ProviderData] = []
    for name in sorted(provider_names):
        report_md = _read_text(files, f"providers/{name}/report.md")
        if report_md is None:
            continue

        citations_data = _read_json(files, f"providers/{name}/citations.json")
        citations = _citations_adapter.validate_python(citations_data) if citations_data else None

        meta_data = _read_json(files, f"providers/{name}/meta.json")
        meta = ProviderMeta.model_validate(meta_data) if meta_data else None

        providers.append(
            ProviderData(name=name, report_md=report_md, citations=citations, meta=meta)
        )

    if not providers:
        raise BundleReadError("No provider reports found")

    # Synthesis (optional)
    synthesis_md = _read_text(files, "synthesis/report.md")

    claims_data = _read_json(files, "synthesis/claims.json")
    claims = ClaimsFile.model_validate(claims_data) if claims_data else None

    follow_ons_data = _read_json(files, "synthesis/follow_ons.json")
    follow_ons = _follow_ons_adapter.validate_python(follow_ons_data) if follow_ons_data else None

    synth_meta_data = _read_json(files, "synthesis/meta.json")
    synthesis_meta = SynthesisMeta.model_validate(synth_meta_data) if synth_meta_data else None

    # Sources (optional)
    sources_data = _read_json(files, "sources/registry.json")
    sources = SourcesRegistry.model_validate(sources_data) if sources_data else None

    # Evidence (optional)
    graph_data = _read_json(files, "evidence/graph.json")
    evidence_graph = EvidenceGraph.model_validate(graph_data) if graph_data else None

    clusters_data = _read_json(files, "evidence/clusters.json")
    evidence_clusters = EvidenceClusters.model_validate(clusters_data) if clusters_data else None

    # History (optional)
    cont_data = _read_json(files, "history/continuations.json")
    continuations = Continuations.model_validate(cont_data) if cont_data else None

    # Attestations (optional)
    attestations: dict[str, Attestation] = {}
    for key in sorted(files):
        if key.startswith("attestations/") and key.endswith(".sig.json"):
            att_path = key[len("attestations/"):]
            att_data = _read_json(files, key)
            if att_data:
                attestations[att_path] = Attestation.model_validate(att_data)

    # Checksums (optional)
    checksums: dict[str, str] | None = None
    checksum_text = _read_text(files, "manifest-sha256.txt")
    if checksum_text:
        checksums = {}
        for line in checksum_text.strip().split("\n"):
            if "  " in line:
                sha, fpath = line.split("  ", 1)
                checksums[fpath] = sha

    # Provenance graph (optional)
    provenance_data = _read_json(files, "provenance/graph.jsonld")

    # Plugins (optional)
    plugin_files: dict[str, bytes] = {}
    for key in sorted(files):
        if key.startswith("plugins/"):
            plugin_path = key[len("plugins/"):]
            plugin_files[plugin_path] = files[key]

    return BundleData(
        manifest=manifest,
        query_md=query_md,
        providers=providers,
        synthesis_md=synthesis_md,
        claims=claims,
        follow_ons=follow_ons,
        synthesis_meta=synthesis_meta,
        sources=sources,
        evidence_graph=evidence_graph,
        evidence_clusters=evidence_clusters,
        continuations=continuations,
        attestations=attestations,
        checksums=checksums,
        provenance_graph=provenance_data,
        plugins=plugin_files,
    )
