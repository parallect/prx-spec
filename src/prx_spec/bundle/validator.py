"""Validation engine for .prx bundles — L0, L1, L2 tiers."""

from __future__ import annotations

import hashlib
import json
import tarfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from prx_spec.bundle.data import BundleData
from prx_spec.bundle.reader import read_bundle
from prx_spec.errors import BundleReadError
from prx_spec.rules import load_rule_pack, run_rules


@dataclass
class LevelResult:
    """Result for a single validation level.

    Three bands:
      errors  — spec violations that block the level.
      warnings — spec-legal but likely wrong (unused source, missing
                 optional-required metadata, etc.).
      recommendations — best-practice advice (naming, content quality,
                 optional-but-encouraged fields). Never blocks the level.
    """

    passed: bool = True
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)


@dataclass
class ValidationResult:
    """Full validation report across all requested levels."""

    bundle_id: str | None = None
    spec_version: str | None = None
    highest_passing_level: int = -1
    levels: dict[str, LevelResult] = field(default_factory=dict)


def validate_archive(path: Path | str, level: Literal[0, 1, 2] = 1) -> ValidationResult:
    """Validate a .prx archive file at the specified level.

    Each level includes all checks from prior levels.
    """
    path = Path(path)
    result = ValidationResult()

    # L0: Structural validity
    l0 = _validate_l0(path)
    result.levels["l0"] = l0
    if not l0.passed:
        return result
    result.highest_passing_level = 0

    if level < 1:
        return result

    # Read the full bundle for L1+
    try:
        bundle = read_bundle(path)
    except BundleReadError as e:
        l0.passed = False
        l0.errors.append(str(e))
        result.highest_passing_level = -1
        return result

    result.bundle_id = bundle.manifest.id
    result.spec_version = bundle.manifest.spec_version

    # L1: Manifest conformance
    l1 = _validate_l1(bundle)
    result.levels["l1"] = l1
    if l1.passed:
        result.highest_passing_level = 1

    if level < 2:
        return result

    # L2: Cross-reference integrity
    l2 = _validate_l2(bundle, path)
    result.levels["l2"] = l2
    if l1.passed and l2.passed:
        result.highest_passing_level = 2

    return result


def validate_bundle(bundle: BundleData, level: Literal[0, 1, 2] = 1) -> ValidationResult:
    """Validate an in-memory BundleData at L1 or L2 (L0 is skipped since it's already parsed)."""
    result = ValidationResult(
        bundle_id=bundle.manifest.id,
        spec_version=bundle.manifest.spec_version,
    )

    # L0 trivially passes for in-memory data
    result.levels["l0"] = LevelResult(passed=True)
    result.highest_passing_level = 0

    if level < 1:
        return result

    l1 = _validate_l1(bundle)
    result.levels["l1"] = l1
    if l1.passed:
        result.highest_passing_level = 1

    if level < 2:
        return result

    l2 = _validate_l2(bundle)
    result.levels["l2"] = l2
    if l1.passed and l2.passed:
        result.highest_passing_level = 2

    return result


def _validate_l0(path: Path) -> LevelResult:
    """L0: Structural validity — archive is valid gzip tar with expected structure."""
    result = LevelResult()

    # Check it's a valid gzipped tar
    try:
        with tarfile.open(path, "r:gz") as tar:
            members = tar.getmembers()
    except (tarfile.TarError, OSError) as e:
        result.passed = False
        result.errors.append(f"Not a valid gzipped tar archive: {e}")
        return result

    if not members:
        result.passed = False
        result.errors.append("Archive is empty")
        return result

    # Check single root directory
    roots = set()
    for m in members:
        parts = m.name.split("/")
        roots.add(parts[0])

    if len(roots) > 1:
        result.passed = False
        result.errors.append(f"Archive has multiple root directories: {roots}")
        return result

    root = roots.pop()

    # Check manifest.json exists
    file_names = {m.name for m in members if m.isfile()}
    if f"{root}/manifest.json" not in file_names:
        result.passed = False
        result.errors.append("Missing required manifest.json")
        return result

    # Check all .json files are valid JSON
    with tarfile.open(path, "r:gz") as tar:
        for member in tar.getmembers():
            if member.isfile() and member.name.endswith(".json"):
                f = tar.extractfile(member)
                if f:
                    try:
                        json.loads(f.read())
                    except json.JSONDecodeError as e:
                        result.passed = False
                        result.errors.append(f"Invalid JSON in {member.name}: {e}")

    return result


def _validate_l1(bundle: BundleData) -> LevelResult:
    """L1: Manifest conformance — structure matches declared flags."""
    result = LevelResult()
    m = bundle.manifest
    provider_names = {p.name for p in bundle.providers}

    # Every provider in manifest must have a directory with report.md
    for pname in m.providers_used:
        if pname not in provider_names:
            result.passed = False
            result.errors.append(
                f"Provider '{pname}' listed in manifest but no report found"
            )

    # Optional meta warnings
    for pname in provider_names:
        provider = next(p for p in bundle.providers if p.name == pname)
        if provider.meta is None:
            result.warnings.append(f"providers/{pname}/meta.json missing (optional)")

    # Check content flags
    if m.has_synthesis and bundle.synthesis_md is None:
        result.passed = False
        result.errors.append("has_synthesis is true but synthesis/report.md missing")

    if m.has_claims and bundle.claims is None:
        result.passed = False
        result.errors.append("has_claims is true but synthesis/claims.json missing")

    if m.has_sources and bundle.sources is None:
        result.passed = False
        result.errors.append("has_sources is true but sources/registry.json missing")

    if m.has_evidence_graph:
        if bundle.evidence_graph is None:
            result.passed = False
            result.errors.append("has_evidence_graph is true but evidence/graph.json missing")
        if bundle.evidence_clusters is None:
            result.passed = False
            result.errors.append("has_evidence_graph is true but evidence/clusters.json missing")

    if m.has_follow_ons and bundle.follow_ons is None:
        result.passed = False
        result.errors.append("has_follow_ons is true but synthesis/follow_ons.json missing")

    if m.has_checksums and bundle.checksums is None:
        result.passed = False
        result.errors.append("has_checksums is true but manifest-sha256.txt missing")

    if m.has_attestations and not bundle.attestations:
        result.passed = False
        result.errors.append("has_attestations is true but no attestation files found")

    # Rule-pack recommendations. Applied at L1 so the structural L0
    # checks pass first. Never flips `passed` — warnings and
    # recommendations are advisory only.
    pack = load_rule_pack()
    for hit, band in run_rules(bundle):
        rule = pack.rules.get(hit.rule_id)
        if not rule:
            continue
        message = hit.format(rule)
        if band == "warning":
            result.warnings.append(message)
        else:
            result.recommendations.append(message)

    return result


def _validate_l2(bundle: BundleData, archive_path: Path | None = None) -> LevelResult:
    """L2: Cross-reference integrity — all IDs resolve correctly."""
    result = LevelResult()

    claim_ids: set[str] = set()
    source_ids: set[str] = set()
    evidence_ids: set[str] = set()
    cluster_ids: set[str] = set()
    providers_used = set(bundle.manifest.providers_used)

    # Collect all claim IDs
    if bundle.claims:
        for claim in bundle.claims.claims:
            claim_ids.add(claim.id)

    # Collect all source IDs
    if bundle.sources:
        for source in bundle.sources.sources:
            source_ids.add(source.id)

    # Collect and validate evidence edges
    if bundle.evidence_graph:
        for edge in bundle.evidence_graph.evidence:
            evidence_ids.add(edge.id)

            if edge.claim_id not in claim_ids:
                result.passed = False
                result.errors.append(
                    f"Evidence '{edge.id}' references claim '{edge.claim_id}' not in claims"
                )

            if edge.source_id not in source_ids:
                result.passed = False
                result.errors.append(
                    f"Evidence '{edge.id}' references source '{edge.source_id}' not in registry"
                )

    # Collect and validate clusters
    if bundle.evidence_clusters:
        for cluster in bundle.evidence_clusters.clusters:
            cluster_ids.add(cluster.id)

            for cid in cluster.claim_ids:
                if cid not in claim_ids:
                    result.passed = False
                    result.errors.append(
                        f"Cluster '{cluster.id}' references claim '{cid}' not in claims"
                    )

    # Validate enhanced claim cross-refs
    if bundle.claims:
        for claim in bundle.claims.claims:
            # Check evidence_ids if present (enhanced claims)
            if hasattr(claim, "evidence_ids") and claim.evidence_ids:
                for eid in claim.evidence_ids:
                    if eid not in evidence_ids:
                        result.passed = False
                        result.errors.append(
                            f"Claim '{claim.id}' references evidence '{eid}' not in graph"
                        )

            # Check cluster_id if present (enhanced claims)
            if hasattr(claim, "cluster_id") and claim.cluster_id:
                if claim.cluster_id not in cluster_ids:
                    result.passed = False
                    result.errors.append(
                        f"Claim '{claim.id}' references cluster "
                        f"'{claim.cluster_id}' not in clusters"
                    )

            # Check providers in supporting/contradicting appear in manifest
            for pname in claim.providers_supporting:
                if pname not in providers_used:
                    result.passed = False
                    result.errors.append(
                        f"Claim '{claim.id}' references provider '{pname}' not in manifest"
                    )
            for pname in claim.providers_contradicting:
                if pname not in providers_used:
                    result.passed = False
                    result.errors.append(
                        f"Claim '{claim.id}' references provider '{pname}' not in manifest"
                    )

    # Validate checksums
    if bundle.checksums and archive_path:
        _validate_checksums(bundle.checksums, archive_path, result)

    return result


def _validate_checksums(
    checksums: dict[str, str], archive_path: Path, result: LevelResult
) -> None:
    """Verify file checksums match actual file contents in the archive."""
    try:
        with tarfile.open(archive_path, "r:gz") as tar:
            # Build map of archive file contents
            root = None
            for member in tar.getmembers():
                if member.isfile():
                    parts = member.name.split("/", 1)
                    if root is None:
                        root = parts[0]
                    rel = parts[1] if len(parts) > 1 else parts[0]
                    if rel in checksums:
                        f = tar.extractfile(member)
                        if f:
                            actual = hashlib.sha256(f.read()).hexdigest()
                            if actual != checksums[rel]:
                                result.passed = False
                                result.errors.append(
                                    f"Checksum mismatch for {rel}: "
                                    f"expected {checksums[rel]}, got {actual}"
                                )
    except tarfile.TarError:
        result.passed = False
        result.errors.append("Cannot read archive for checksum validation")
