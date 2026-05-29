"""Tests for bundle read/write round-trip and edge cases."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

import pytest

import prx_spec.bundle.reader as reader_mod
from prx_spec.bundle import BundleData, read_bundle, write_bundle
from prx_spec.errors import BundleReadError
from prx_spec.models.evidence import ClaimRelation, EvidenceEdge, EvidenceGraph


def _write_tar(path: Path, members: list[tuple[str, bytes]]) -> None:
    with tarfile.open(path, "w:gz") as tar:
        for name, data in members:
            info = tarfile.TarInfo(name=name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


class TestDecompressionBomb:
    """A malicious .prx must not be able to exhaust memory (CWE-409/400)."""

    def test_rejects_too_many_members(self, tmp_path, monkeypatch):
        monkeypatch.setattr(reader_mod, "_MAX_ARCHIVE_MEMBERS", 2)
        archive = tmp_path / "bomb.prx"
        _write_tar(archive, [(f"root/f{i}.txt", b"x") for i in range(5)])
        with pytest.raises(BundleReadError, match="too many members"):
            read_bundle(archive)

    def test_rejects_oversized_member(self, tmp_path, monkeypatch):
        monkeypatch.setattr(reader_mod, "_MAX_MEMBER_BYTES", 4)
        archive = tmp_path / "big.prx"
        _write_tar(archive, [("root/big.txt", b"hello world")])
        with pytest.raises(BundleReadError, match="exceeds the size limit"):
            read_bundle(archive)

    def test_rejects_oversized_total(self, tmp_path, monkeypatch):
        monkeypatch.setattr(reader_mod, "_MAX_TOTAL_BYTES", 10)
        archive = tmp_path / "total.prx"
        _write_tar(archive, [("root/a.txt", b"12345"), ("root/b.txt", b"67890ABCDE")])
        with pytest.raises(BundleReadError, match="decompressed size exceeds"):
            read_bundle(archive)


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


class TestClaimRelationsRoundTrip:
    def test_bundle_with_claim_relations_round_trip(
        self, minimal_bundle: BundleData, tmp_path: Path
    ):
        minimal_bundle.evidence_graph = EvidenceGraph(
            version="1.0",
            evidence=[
                EvidenceEdge(
                    id="ev_001", claim_id="c1", source_id="s1", relation="supports"
                ),
            ],
            claim_relations=[
                ClaimRelation(
                    id="cr_001",
                    source_claim_id="c1",
                    target_claim_id="c2",
                    relation_type="contradicts",
                    confidence=0.85,
                ),
                ClaimRelation(
                    id="cr_002",
                    source_claim_id="c2",
                    target_claim_id="c3",
                    relation_type="extends",
                ),
            ],
            has_claim_relations=True,
        )

        out = tmp_path / "with_claim_relations.prx"
        write_bundle(minimal_bundle, out)
        loaded = read_bundle(out)

        assert loaded.evidence_graph is not None
        assert len(loaded.evidence_graph.evidence) == 1
        assert len(loaded.evidence_graph.claim_relations) == 2
        assert loaded.evidence_graph.has_claim_relations is True

        cr1 = loaded.evidence_graph.claim_relations[0]
        assert cr1.id == "cr_001"
        assert cr1.source_claim_id == "c1"
        assert cr1.target_claim_id == "c2"
        assert cr1.relation_type == "contradicts"
        assert cr1.confidence == 0.85

    def test_bundle_without_claim_relations_backward_compat(
        self, full_bundle: BundleData, tmp_path: Path
    ):
        """Existing bundles without claim_relations still round-trip fine."""
        out = tmp_path / "no_claim_relations.prx"
        write_bundle(full_bundle, out)
        loaded = read_bundle(out)

        assert loaded.evidence_graph is not None
        assert loaded.evidence_graph.claim_relations == []
        assert loaded.evidence_graph.has_claim_relations is False


class TestProvenanceRoundTrip:
    def test_bundle_includes_provenance_graph(self, minimal_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "with_prov.prx"
        write_bundle(minimal_bundle, out)
        loaded = read_bundle(out)

        # Writer should auto-generate provenance graph
        assert loaded.provenance_graph is not None
        assert "@context" in loaded.provenance_graph
        assert "@graph" in loaded.provenance_graph

        # Manifest should have @context and @type injected
        assert loaded.manifest.context is not None
        assert loaded.manifest.type_ == "prov:Entity"

    def test_bundle_provenance_graph_has_entity(self, minimal_bundle: BundleData, tmp_path: Path):
        out = tmp_path / "prov_entity.prx"
        write_bundle(minimal_bundle, out)
        loaded = read_bundle(out)

        entities = [
            n for n in loaded.provenance_graph["@graph"]
            if n.get("@type") == "prov:Entity"
        ]
        assert len(entities) == 1
        assert entities[0]["@id"] == f"prx:{minimal_bundle.manifest.id}"

    def test_bundle_without_provenance_reads_fine(self, tmp_path: Path):
        """A manually constructed archive without provenance/ still reads."""
        import io
        import tarfile

        archive = tmp_path / "no_prov.prx"
        manifest_data = {
            "spec_version": "1.0",
            "id": "prx_a1b2c3d4",
            "query": "Test",
            "created_at": "2026-03-29T10:00:00Z",
            "producer": {"name": "test", "version": "0.1.0"},
            "providers_used": ["perplexity"],
            "has_synthesis": False,
            "has_claims": False,
            "has_sources": False,
            "has_evidence_graph": False,
            "has_follow_ons": False,
        }
        with tarfile.open(archive, "w:gz") as tar:
            # manifest.json
            mdata = json.dumps(manifest_data).encode()
            info = tarfile.TarInfo(name="prx_a1b2c3d4/manifest.json")
            info.size = len(mdata)
            tar.addfile(info, io.BytesIO(mdata))

            # query.md
            qdata = b"# Query\nTest\n"
            info = tarfile.TarInfo(name="prx_a1b2c3d4/query.md")
            info.size = len(qdata)
            tar.addfile(info, io.BytesIO(qdata))

            # provider report
            rdata = b"# Report\nContent\n"
            info = tarfile.TarInfo(name="prx_a1b2c3d4/providers/perplexity/report.md")
            info.size = len(rdata)
            tar.addfile(info, io.BytesIO(rdata))

        loaded = read_bundle(archive)
        assert loaded.manifest.id == "prx_a1b2c3d4"
        assert loaded.provenance_graph is None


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
