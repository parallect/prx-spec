"""Write a BundleData to a .prx (tar.gz) archive."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

from prx_spec.bundle.data import BundleData
from prx_spec.errors import BundleWriteError
from prx_spec.provenance import PRX_JSONLD_CONTEXT, build_provenance_graph


def _to_json_bytes(obj: object) -> bytes:
    """Serialize a Pydantic model or list to canonical JSON bytes."""
    if hasattr(obj, "model_dump"):
        data = obj.model_dump(mode="json", exclude_none=True, by_alias=True)
    elif isinstance(obj, list):
        data = [
            item.model_dump(mode="json", exclude_none=True, by_alias=True)
            if hasattr(item, "model_dump")
            else item
            for item in obj
        ]
    else:
        data = obj
    return json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")


def _add_bytes(tar: tarfile.TarFile, arcname: str, data: bytes) -> None:
    """Add raw bytes as a file to the tar archive."""
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    tar.addfile(info, io.BytesIO(data))


def write_bundle(bundle: BundleData, output_path: Path | str) -> Path:
    """Write a BundleData to a .prx (gzipped tar) archive.

    Files are added in deterministic order for reproducible archives.
    Returns the path to the written file.
    """
    output_path = Path(output_path)
    root = bundle.manifest.id

    # Inject @context and @type if not already set
    if bundle.manifest.context is None:
        bundle.manifest.context = PRX_JSONLD_CONTEXT
    if bundle.manifest.type_ is None:
        bundle.manifest.type_ = "prov:Entity"

    # Build provenance graph if not already provided
    if bundle.provenance_graph is None:
        bundle.provenance_graph = build_provenance_graph(bundle.manifest)

    try:
        with tarfile.open(output_path, "w:gz") as tar:
            # 1. manifest.json (REQUIRED)
            _add_bytes(tar, f"{root}/manifest.json", _to_json_bytes(bundle.manifest))

            # 2. query.md (REQUIRED)
            _add_bytes(tar, f"{root}/query.md", bundle.query_md.encode("utf-8"))

            # 3. providers/ (REQUIRED, deterministic order)
            for provider in sorted(bundle.providers, key=lambda p: p.name):
                prefix = f"{root}/providers/{provider.name}"
                _add_bytes(tar, f"{prefix}/report.md", provider.report_md.encode("utf-8"))

                if provider.citations is not None:
                    _add_bytes(tar, f"{prefix}/citations.json", _to_json_bytes(provider.citations))

                if provider.meta is not None:
                    _add_bytes(tar, f"{prefix}/meta.json", _to_json_bytes(provider.meta))

            # 4. synthesis/ (optional)
            if bundle.synthesis_md is not None:
                _add_bytes(
                    tar, f"{root}/synthesis/report.md", bundle.synthesis_md.encode("utf-8")
                )

            if bundle.claims is not None:
                _add_bytes(tar, f"{root}/synthesis/claims.json", _to_json_bytes(bundle.claims))

            if bundle.follow_ons is not None:
                _add_bytes(
                    tar, f"{root}/synthesis/follow_ons.json", _to_json_bytes(bundle.follow_ons)
                )

            if bundle.synthesis_meta is not None:
                _add_bytes(
                    tar, f"{root}/synthesis/meta.json", _to_json_bytes(bundle.synthesis_meta)
                )

            # 5. sources/ (optional)
            if bundle.sources is not None:
                _add_bytes(
                    tar, f"{root}/sources/registry.json", _to_json_bytes(bundle.sources)
                )

            # 6. evidence/ (optional)
            if bundle.evidence_graph is not None:
                _add_bytes(
                    tar, f"{root}/evidence/graph.json", _to_json_bytes(bundle.evidence_graph)
                )

            if bundle.evidence_clusters is not None:
                _add_bytes(
                    tar,
                    f"{root}/evidence/clusters.json",
                    _to_json_bytes(bundle.evidence_clusters),
                )

            # 7. history/ (optional)
            if bundle.continuations is not None:
                _add_bytes(
                    tar,
                    f"{root}/history/continuations.json",
                    _to_json_bytes(bundle.continuations),
                )

            # 8. attestations/ (optional, deterministic key order)
            for att_path in sorted(bundle.attestations.keys()):
                _add_bytes(
                    tar,
                    f"{root}/attestations/{att_path}",
                    _to_json_bytes(bundle.attestations[att_path]),
                )

            # 9. checksums (optional)
            if bundle.checksums is not None:
                lines = [
                    f"{sha}  {path}" for path, sha in sorted(bundle.checksums.items())
                ]
                _add_bytes(
                    tar,
                    f"{root}/manifest-sha256.txt",
                    ("\n".join(lines) + "\n").encode("utf-8"),
                )

            # 10. provenance/ (optional)
            if bundle.provenance_graph is not None:
                prov_bytes = json.dumps(
                    bundle.provenance_graph, indent=2, ensure_ascii=False
                ).encode("utf-8")
                _add_bytes(tar, f"{root}/provenance/graph.jsonld", prov_bytes)

            # 11. plugins/ (optional, raw bytes)
            for plugin_path in sorted(bundle.plugins.keys()):
                _add_bytes(tar, f"{root}/plugins/{plugin_path}", bundle.plugins[plugin_path])

    except Exception as e:
        raise BundleWriteError(f"Failed to write bundle to {output_path}: {e}") from e

    return output_path
