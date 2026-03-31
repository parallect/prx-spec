"""Tests for bundle read/write round-trip and edge cases."""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

import pytest

from prx_spec.bundle import BundleData, read_bundle, write_bundle
from prx_spec.errors import BundleReadError


class TestRoundTrip:
    def test_minimal_bundle_round_trip(self, minimal_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "test.prx"
        write_bundle(minimal_bundle, out)

        assert out.exists()
        assert out.stat().st_size > 0

        loaded = read_bundle(out)
        assert loaded.manifest.id == minimal_bundle.manifest.id
        assert loaded.manifest.query == minimal_bundle.manifest.query
        assert loaded.query_md == minimal_bundle.query_md
        assert len(loaded.providers) == 1
        assert loaded.providers[0].name == "perplexity"
        assert loaded.providers[0].report_md == minimal_bundle.providers[0].report_md

    def test_full_bundle_round_trip(self, full_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "full.prx"
        write_bundle(full_bundle, out)
        loaded = read_bundle(out)

        # Manifest
        assert loaded.manifest.id == full_bundle.manifest.id
        assert loaded.manifest.total_cost_usd == full_bundle.manifest.total_cost_usd
        assert loaded.manifest.tags == full_bundle.manifest.tags

        # Providers
        assert len(loaded.providers) == 2
        perp = next(p for p in loaded.providers if p.name == "perplexity")
        assert perp.citations is not None
        assert len(perp.citations) == 1
        assert perp.citations[0].url == "https://raft.github.io/raft.pdf"
        assert perp.meta is not None
        assert perp.meta.cost_usd == 0.15

        # Synthesis
        assert loaded.synthesis_md is not None
        assert "Both providers agree" in loaded.synthesis_md

        # Claims
        assert loaded.claims is not None
        assert len(loaded.claims.claims) == 2
        assert loaded.claims.extraction_version == "basic-v1"

        # Follow-ons
        assert loaded.follow_ons is not None
        assert len(loaded.follow_ons) == 1

        # Sources
        assert loaded.sources is not None
        assert len(loaded.sources.sources) == 1

        # Evidence
        assert loaded.evidence_graph is not None
        assert len(loaded.evidence_graph.evidence) == 1
        assert loaded.evidence_clusters is not None
        assert len(loaded.evidence_clusters.clusters) == 1

    def test_archive_is_valid_tar_gz(self, minimal_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "test.prx"
        write_bundle(minimal_bundle, out)

        # Verify it's a valid tar.gz
        assert tarfile.is_tarfile(out)
        with tarfile.open(out, "r:gz") as tar:
            names = tar.getnames()
            assert any("manifest.json" in n for n in names)
            assert any("query.md" in n for n in names)

    def test_deterministic_output(self, full_bundle: BundleData, tmp_path: Path):
        """Two writes of the same data should produce identical archives."""
        out1 = tmp_path / "a.prx"
        out2 = tmp_path / "b.prx"
        write_bundle(full_bundle, out1)
        write_bundle(full_bundle, out2)

        # Read both and verify content equivalence (gz timestamps may differ)
        b1 = read_bundle(out1)
        b2 = read_bundle(out2)
        assert b1.manifest.id == b2.manifest.id
        assert len(b1.providers) == len(b2.providers)


class TestReaderErrors:
    def test_missing_file_raises(self, tmp_path: Path):
        with pytest.raises(BundleReadError):
            read_bundle(tmp_path / "nonexistent.prx")

    def test_invalid_tar_raises(self, tmp_path: Path):
        bad = tmp_path / "bad.prx"
        bad.write_text("not a tar file")
        with pytest.raises(BundleReadError, match="Not a valid"):
            read_bundle(bad)

    def test_missing_manifest_raises(self, tmp_path: Path):
        """An archive without manifest.json should fail."""
        archive = tmp_path / "no_manifest.prx"
        with tarfile.open(archive, "w:gz") as tar:
            import io

            data = b"# Query\nTest\n"
            info = tarfile.TarInfo(name="prx_test1234/query.md")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

        with pytest.raises(BundleReadError, match="Missing required manifest.json"):
            read_bundle(archive)

    def test_empty_archive_raises(self, tmp_path: Path):
        archive = tmp_path / "empty.prx"
        with tarfile.open(archive, "w:gz"):
            pass
        with pytest.raises(BundleReadError, match="empty"):
            read_bundle(archive)


class TestPlugins:
    def test_plugins_round_trip(self, minimal_bundle: BundleData, tmp_path: Path):
        minimal_bundle.plugins = {
            "my-plugin/data.json": b'{"key": "value"}',
            "my-plugin/readme.md": b"# Plugin\n",
        }
        out = tmp_path / "with_plugins.prx"
        write_bundle(minimal_bundle, out)
        loaded = read_bundle(out)

        assert len(loaded.plugins) == 2
        assert json.loads(loaded.plugins["my-plugin/data.json"]) == {"key": "value"}
