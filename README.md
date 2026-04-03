# prx-spec

Reference implementation of the [.prx file format](https://github.com/parallect/prx-spec) -- the open standard for packaging multi-provider AI research into portable, verifiable bundles.

A `.prx` file is a gzipped tar archive containing markdown reports, structured claims, source registries, evidence graphs, and cryptographic attestations. Think of it as a "research paper in a zip file" that any tool can read, write, and verify.

## What's in a .prx bundle?

```
prx_a1b2c3d4/
  manifest.json             # What's in the bundle, who made it, when
  query.md                  # The original research question
  providers/
    perplexity/report.md    # Full report from each provider
    gemini/report.md
    openai/report.md
  synthesis/
    report.md               # Unified synthesis across all providers
    claims.json             # Extracted claims with provider agreement
  sources/registry.json     # Deduplicated, quality-scored sources
  evidence/                 # Claim-source relationship graph (enhanced)
  attestations/             # Ed25519 signatures for provenance
```

Every file is human-readable text or JSON. You can untar a `.prx` and read it in any text editor.

## Install

```bash
pip install prx-spec
```

Or with [uv](https://docs.astral.sh/uv/):

```bash
uv add prx-spec
```

Requires Python 3.10+.

## Usage

### Read a bundle

```python
from prx_spec import read_bundle

bundle = read_bundle("research.prx")

print(bundle.manifest.query)
print(bundle.manifest.providers_used)

for provider in bundle.providers:
    print(f"{provider.name}: {len(provider.report_md)} chars")

if bundle.synthesis_md:
    print(bundle.synthesis_md[:200])
```

### Write a bundle

```python
from prx_spec import BundleData, ProviderData, write_bundle
from prx_spec.models import Manifest, Producer

manifest = Manifest(
    spec_version="1.0",
    id="prx_a1b2c3d4",
    query="What are the tradeoffs of consensus algorithms?",
    created_at="2026-03-29T10:30:00Z",
    producer=Producer(name="my-tool", version="0.1.0"),
    providers_used=["perplexity", "gemini"],
    has_synthesis=False,
    has_claims=False,
    has_sources=False,
    has_evidence_graph=False,
    has_follow_ons=False,
)

bundle = BundleData(
    manifest=manifest,
    query_md="# Research Query\n\nWhat are the tradeoffs of consensus algorithms?",
    providers=[
        ProviderData(name="perplexity", report_md="# Perplexity Report\n\n..."),
        ProviderData(name="gemini", report_md="# Gemini Report\n\n..."),
    ],
)

write_bundle(bundle, "research.prx")
```

### Validate a bundle

Three validation levels:

- **L0 (structural):** Valid archive, required files present
- **L1 (manifest conformance):** Providers listed in manifest match directories
- **L2 (cross-reference):** Claims reference real providers, sources are consistent

```python
from prx_spec import validate_archive, validate_bundle

# Validate a .prx file on disk
result = validate_archive("research.prx")

# Or validate an in-memory bundle
result = validate_bundle(bundle)

print(result.valid)  # True if all levels pass
for level in result.levels:
    print(f"L{level.level}: {'pass' if level.passed else 'fail'}")
    for error in level.errors:
        print(f"  error: {error}")
```

### Sign and verify bundles

Ed25519 cryptographic attestations for provenance. Keys are stored at `~/.config/parallect/keys/`.

```python
from prx_spec import generate_keypair, sign_attestation, verify_attestation
from prx_spec.models import Attestation, Signer, Subject

# Generate a signing keypair (once)
keypair = generate_keypair()
print(keypair.key_id)  # prx_pub_a1b2c3d4e5f6...

# Sign an attestation
attestation = Attestation(
    type="bundle",
    signer=Signer(type="researcher", key_id=keypair.key_id),
    subject=Subject(file="manifest.json", sha256="abc123..."),
)
signed = sign_attestation(attestation, keypair.private_key)

# Verify
is_valid = verify_attestation(signed, keypair.public_key)
```

## Pydantic models

All format structures are Pydantic v2 models with full type annotations. Use them directly for custom tooling:

```python
from prx_spec.models import (
    Manifest,
    Citation,
    ProviderMeta,
    BasicClaim,
    EnhancedClaim,
    ClaimsFile,
    Source,
    SourcesRegistry,
    EvidenceGraph,
    Attestation,
)
```

Every model accepts `x-` prefixed extension keys via `model_config = ConfigDict(extra="allow")`.

## JSON Schemas

Pre-exported JSON Schemas live in `schemas/v1/` for use with non-Python tools:

```
schemas/v1/
  manifest.json
  citations.json
  provider-meta.json
  claims.json
  follow-ons.json
  sources-registry.json
  evidence-graph.json
  evidence-clusters.json
  continuations.json
  attestation.json
```

Regenerate them:

```python
from prx_spec.schemas import export_schemas
export_schemas("schemas/v1")
```

## Best Practices

See [docs/best-practices.md](docs/best-practices.md) for recommended implementation practices, including:

- **Response Hashing** — Hash raw provider responses at receipt time (SHA-256) and record them in `input_report_hashes`. Since no AI provider signs text responses today, this is the strongest practical measure for establishing chain of custody over provider outputs.
- **Claim Type Classification** — Use the standardized taxonomy from `prx_spec.claim_types` for consistent claim categorization.
- **Provenance Graphs** — Include W3C PROV-O provenance graphs for full research lineage.
- **Attestation Signing** — Sign bundle-level attestations with Ed25519 for verifiable provenance.

## Development

```bash
git clone https://github.com/parallect/prx-spec.git
cd prx-spec
uv sync --group dev
uv run pytest
uv run ruff check .
```

## License

MIT