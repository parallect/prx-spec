"""Tests for validation engine — L0, L1, L2."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

from prx_spec.bundle import BundleData, write_bundle
from prx_spec.bundle.validator import validate_archive, validate_bundle


class TestL0:
    def test_valid_archive_passes_l0(self, minimal_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "test.prx"
        write_bundle(minimal_bundle, out)
        result = validate_archive(out, level=0)
        assert result.levels["l0"].passed
        assert result.highest_passing_level == 0

    def test_non_tar_fails_l0(self, tmp_path: Path):
        bad = tmp_path / "bad.prx"
        bad.write_text("not a tar")
        result = validate_archive(bad, level=0)
        assert not result.levels["l0"].passed
        assert "Not a valid" in result.levels["l0"].errors[0]

    def test_empty_archive_fails_l0(self, tmp_path: Path):
        empty = tmp_path / "empty.prx"
        with tarfile.open(empty, "w:gz"):
            pass
        result = validate_archive(empty, level=0)
        assert not result.levels["l0"].passed

    def test_missing_manifest_fails_l0(self, tmp_path: Path):
        archive = tmp_path / "no_manifest.prx"
        with tarfile.open(archive, "w:gz") as tar:
            data = b"# Query\nTest\n"
            info = tarfile.TarInfo(name="prx_test1234/query.md")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        result = validate_archive(archive, level=0)
        assert not result.levels["l0"].passed
        assert "manifest.json" in result.levels["l0"].errors[0]

    def test_invalid_json_fails_l0(self, tmp_path: Path):
        archive = tmp_path / "bad_json.prx"
        with tarfile.open(archive, "w:gz") as tar:
            # Valid manifest
            manifest = json.dumps({
                "spec_version": "1.0", "id": "prx_a1b2c3d4", "query": "Test",
                "created_at": "2026-03-29T00:00:00Z",
                "producer": {"name": "t", "version": "0.1"},
                "providers_used": ["test"],
                "has_synthesis": False, "has_claims": False, "has_sources": False,
                "has_evidence_graph": False, "has_follow_ons": False,
            }).encode()
            info = tarfile.TarInfo(name="prx_a1b2c3d4/manifest.json")
            info.size = len(manifest)
            tar.addfile(info, io.BytesIO(manifest))

            # Invalid JSON file
            bad = b"{invalid json"
            info2 = tarfile.TarInfo(name="prx_a1b2c3d4/providers/test/meta.json")
            info2.size = len(bad)
            tar.addfile(info2, io.BytesIO(bad))

        result = validate_archive(archive, level=0)
        assert not result.levels["l0"].passed


class TestL1:
    def test_minimal_passes_l1(self, minimal_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "test.prx"
        write_bundle(minimal_bundle, out)
        result = validate_archive(out, level=1)
        assert result.levels["l1"].passed
        assert result.highest_passing_level == 1

    def test_full_passes_l1(self, full_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "full.prx"
        write_bundle(full_bundle, out)
        result = validate_archive(out, level=1)
        assert result.levels["l1"].passed

    def test_missing_provider_fails_l1(self, minimal_bundle: BundleData):
        """Manifest says perplexity, but no provider data exists."""
        minimal_bundle.providers = []
        result = validate_bundle(minimal_bundle, level=1)
        assert not result.levels["l1"].passed
        assert any("perplexity" in e for e in result.levels["l1"].errors)

    def test_has_synthesis_but_no_report_fails_l1(self, minimal_bundle: BundleData):
        minimal_bundle.manifest.has_synthesis = True
        result = validate_bundle(minimal_bundle, level=1)
        assert not result.levels["l1"].passed
        assert any("synthesis/report.md" in e for e in result.levels["l1"].errors)

    def test_has_claims_but_no_claims_fails_l1(self, minimal_bundle: BundleData):
        minimal_bundle.manifest.has_claims = True
        result = validate_bundle(minimal_bundle, level=1)
        assert not result.levels["l1"].passed

    def test_missing_meta_is_warning(self, minimal_bundle: BundleData):
        result = validate_bundle(minimal_bundle, level=1)
        assert result.levels["l1"].passed
        assert any("meta.json missing" in w for w in result.levels["l1"].warnings)

    def test_in_memory_passes_l1(self, full_bundle: BundleData):
        result = validate_bundle(full_bundle, level=1)
        assert result.levels["l1"].passed
        assert result.highest_passing_level == 1


class TestL2:
    def test_full_passes_l2(self, full_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "full.prx"
        write_bundle(full_bundle, out)
        result = validate_archive(out, level=2)
        assert result.levels["l2"].passed
        assert result.highest_passing_level == 2

    def test_dangling_evidence_claim_ref_fails_l2(self, full_bundle: BundleData):
        """Evidence references a claim that doesn't exist."""
        from prx_spec.models.evidence import EvidenceEdge

        full_bundle.evidence_graph.evidence.append(
            EvidenceEdge(
                id="ev_bad",
                claim_id="claim_nonexistent",
                source_id="src_001",
                relation="supports",
            )
        )
        result = validate_bundle(full_bundle, level=2)
        assert not result.levels["l2"].passed
        assert any("claim_nonexistent" in e for e in result.levels["l2"].errors)

    def test_dangling_evidence_source_ref_fails_l2(self, full_bundle: BundleData):
        """Evidence references a source that doesn't exist."""
        from prx_spec.models.evidence import EvidenceEdge

        full_bundle.evidence_graph.evidence.append(
            EvidenceEdge(
                id="ev_bad",
                claim_id="claim_001",
                source_id="src_nonexistent",
                relation="supports",
            )
        )
        result = validate_bundle(full_bundle, level=2)
        assert not result.levels["l2"].passed
        assert any("src_nonexistent" in e for e in result.levels["l2"].errors)

    def test_dangling_cluster_claim_ref_fails_l2(self, full_bundle: BundleData):
        """Cluster references a claim not in claims list."""
        full_bundle.evidence_clusters.clusters[0].claim_ids.append("claim_ghost")
        result = validate_bundle(full_bundle, level=2)
        assert not result.levels["l2"].passed
        assert any("claim_ghost" in e for e in result.levels["l2"].errors)

    def test_claim_provider_not_in_manifest_fails_l2(self, full_bundle: BundleData):
        """Claim references a provider not in manifest.providers_used."""
        full_bundle.claims.claims[0].providers_supporting.append("unknown_provider")
        result = validate_bundle(full_bundle, level=2)
        assert not result.levels["l2"].passed
        assert any("unknown_provider" in e for e in result.levels["l2"].errors)

    def test_in_memory_l2(self, full_bundle: BundleData):
        result = validate_bundle(full_bundle, level=2)
        assert result.highest_passing_level == 2
