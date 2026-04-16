# Changelog

## 0.1.0 (2026-04-01)

Initial open source release.

- Parallect Research eXchange (.prx) bundle format: gzipped tar with manifest, reports, claims, sources, and evidence
- Pydantic v2 models for all bundle components (Manifest, ClaimsFile, SourcesRegistry, EvidenceGraph, Attestation)
- Bundle reader/writer with streaming tar I/O
- L0-L2 validation (`validate_archive`, `validate_bundle`)
- Bundle merge and disagreement detection (`merge_bundles`, `compute_disagreement`)
- Ed25519 attestation signing and verification via PyNaCl
- JSON Schema export for all models under `schemas/v1/`
