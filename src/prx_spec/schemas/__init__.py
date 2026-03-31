"""Generate JSON Schema files from Pydantic models.

Usage: uv run python -m prx_spec.schemas.export
"""

from __future__ import annotations

import json
from pathlib import Path

from prx_spec.models.attestation_models import Attestation
from prx_spec.models.evidence import EvidenceClusters, EvidenceGraph
from prx_spec.models.history import Continuations
from prx_spec.models.manifest import Manifest
from prx_spec.models.provider import Citation, ProviderMeta
from prx_spec.models.sources import SourcesRegistry
from prx_spec.models.synthesis import ClaimsFile, FollowOn

SCHEMA_DIR = Path(__file__).parent.parent.parent.parent / "schemas" / "v1"

MODELS = {
    "manifest.json": Manifest,
    "citations.json": Citation,
    "provider-meta.json": ProviderMeta,
    "claims.json": ClaimsFile,
    "follow-ons.json": FollowOn,
    "sources-registry.json": SourcesRegistry,
    "evidence-graph.json": EvidenceGraph,
    "evidence-clusters.json": EvidenceClusters,
    "continuations.json": Continuations,
    "attestation.json": Attestation,
}


def export_schemas(output_dir: Path | None = None) -> None:
    """Export all model JSON Schemas to the output directory."""
    out = output_dir or SCHEMA_DIR
    out.mkdir(parents=True, exist_ok=True)

    for filename, model in MODELS.items():
        schema = model.model_json_schema()
        path = out / filename
        path.write_text(json.dumps(schema, indent=2, ensure_ascii=False) + "\n")
        print(f"  {path}")


if __name__ == "__main__":
    print("Exporting JSON Schemas...")
    export_schemas()
    print("Done.")
