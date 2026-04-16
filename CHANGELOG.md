# Changelog

## 0.2.0 (2026-04-16)

Manifest schema 1.1 — aligns Python spec with fields that `parallect.ai` has been emitting since the commercial tier/budget rollout.

- Manifest: new optional fields `tier`, `budget_tier`, `research_mode`, `synthesis_mode`, `parallect_version`
- Manifest: new optional fields `collection_id`, `collection_slug` — preserves prxhub collection association through bundle round-trip
- Manifest: new `provider_breakdown: list[ProviderBreakdown]` — per-provider status, duration, and cost
- New `ProviderBreakdown` model exported from `prx_spec.models`
- Default `spec_version` bumped to `"1.1"` (older 1.0 bundles still parse — all new fields are optional)

## 0.1.0 (2026-04-01)

Initial open source release.

- Parallect Research eXchange (.prx) bundle format: gzipped tar with manifest, reports, claims, sources, and evidence
- Pydantic v2 models for all bundle components (Manifest, ClaimsFile, SourcesRegistry, EvidenceGraph, Attestation)
- Bundle reader/writer with streaming tar I/O
- L0-L2 validation (`validate_archive`, `validate_bundle`)
- Bundle merge and disagreement detection (`merge_bundles`, `compute_disagreement`)
- Ed25519 attestation signing and verification via PyNaCl
- JSON Schema export for all models under `schemas/v1/`
