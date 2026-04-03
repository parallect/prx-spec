# PRX Bundle Best Practices

This document describes RECOMMENDED practices for PRX bundle producers. Following these practices strengthens the verifiability and trustworthiness of research bundles.

The key words "MUST", "MUST NOT", "REQUIRED", "SHALL", "SHALL NOT", "SHOULD", "SHOULD NOT", "RECOMMENDED", "MAY", and "OPTIONAL" in this document are to be interpreted as described in [RFC 2119](https://www.rfc-editor.org/rfc/rfc2119).

---

## Response Hashing (RECOMMENDED)

### Why

No major AI provider cryptographically signs their text responses today. When a PRX bundle claims "Perplexity said X," there is no first-party proof that the response is authentic. Response hashing at receipt time establishes a **chain of custody** — it proves that the content in the bundle matches exactly what the aggregator received from the provider, with no modifications after the fact.

This is **second-party (aggregator-level) attestation**: the aggregator records what it received. It is not first-party (provider-level) attestation, which would require providers to sign their own responses. Until providers adopt response signing, aggregator-side hashing is the strongest practical measure available.

### What

Implementations SHOULD compute a SHA-256 hash of each provider's **raw response body** immediately upon receipt, before any parsing, normalization, or processing. The hash SHOULD be hex-encoded (lowercase) and recorded alongside the provider name.

This creates an immutable fingerprint: if the response content changes at any point during processing, the hash will no longer match.

### Where

The `input_report_hashes` field in `AttestationContext` is designed for this purpose. It is a dictionary mapping provider names to their hex-encoded SHA-256 hashes:

```json
{
  "context": {
    "input_report_hashes": {
      "perplexity": "a3f2b8c1d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0c1d2e3f4a5b6c7d8e9f0a1",
      "gemini": "b4c3d2e1f0a9b8c7d6e5f4a3b2c1d0e9f8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c3",
      "openai": "c5d4e3f2a1b0c9d8e7f6a5b4c3d2e1f0a9b8c7d6e5f4a3b2c1d0e9f8a7b6c5d4"
    }
  }
}
```

This field is part of the attestation schema (see `schemas/v1/attestation.json`) and the `AttestationContext` model in `prx_spec.models.attestation_models`.

### How

#### Python

```python
import hashlib

def hash_provider_response(raw_body: bytes) -> str:
    """Hash a raw provider response at receipt time.

    Args:
        raw_body: The raw bytes of the HTTP response body,
                  captured before any decoding or processing.

    Returns:
        Hex-encoded SHA-256 hash (lowercase).
    """
    return hashlib.sha256(raw_body).hexdigest()


# Usage — hash immediately on receipt, before processing
raw_response = http_client.get(provider_url).content  # raw bytes
response_hash = hash_provider_response(raw_response)

# Later, when building the attestation context:
from prx_spec.models import AttestationContext

context = AttestationContext(
    input_report_hashes={
        "perplexity": hash_provider_response(perplexity_raw),
        "gemini": hash_provider_response(gemini_raw),
        "openai": hash_provider_response(openai_raw),
    }
)
```

#### TypeScript

```typescript
import { createHash } from "crypto";

function hashProviderResponse(rawBody: Buffer): string {
  // Hash immediately on receipt, before any processing
  return createHash("sha256").update(rawBody).digest("hex");
}

// Usage
const rawResponse = await fetch(providerUrl).then((r) => r.arrayBuffer());
const responseHash = hashProviderResponse(Buffer.from(rawResponse));

// When building attestation context:
const context = {
  input_report_hashes: {
    perplexity: hashProviderResponse(perplexityRaw),
    gemini: hashProviderResponse(geminiRaw),
    openai: hashProviderResponse(openaiRaw),
  },
};
```

### Important Notes

- Hash the **raw bytes** of the response body, not a decoded or processed version.
- Compute the hash **immediately** upon receipt — before JSON parsing, markdown extraction, or any transformation.
- Use **lowercase hex encoding** for consistency across implementations.
- The provider key in `input_report_hashes` SHOULD match the provider directory name used in the bundle (e.g., `"perplexity"`, `"gemini"`, `"openai"`).

---

## Claim Type Classification (RECOMMENDED)

Implementations SHOULD classify extracted claims using the recommended claim type taxonomy defined in `prx_spec.claim_types`.

### Recommended Types

The `RECOMMENDED_CLAIM_TYPES` list includes: `quantitative_finding`, `null_finding`, `mechanism`, `causal_relation`, `categorical_statement`, `conditional_hypothesis`, `definition`, `comparison`, `prediction`, and `recommendation`.

Each type has a description and example in `CLAIM_TYPE_DESCRIPTIONS`.

### Using LLM Classification

For consistent automated classification, implementations SHOULD use the `LLM_CLASSIFICATION_PROMPT` provided in `prx_spec.claim_types`. This prompt:

- Defines each claim type with descriptions and examples
- Instructs the LLM to return exactly one type per claim
- Handles edge cases and ambiguous claims

When prompting LLMs for classification, implementations SHOULD include concrete examples alongside the prompt to improve accuracy. The `classify_claim_type()` function provides a reference implementation using keyword-based classification as a fallback.

---

## Provenance Graph (RECOMMENDED)

Implementations SHOULD include a W3C PROV-O provenance graph in all bundles at `provenance/graph.jsonld`.

### Why

A provenance graph captures the full lineage of a research bundle: which providers contributed, how synthesis was derived, and what processing stages occurred. This supports auditability and enables downstream tools to reason about how conclusions were reached.

### How

The `prx_spec.provenance` module provides:

- `PRX_JSONLD_CONTEXT` — a JSON-LD `@context` mapping PRX terms to Schema.org and W3C PROV-O URIs
- `build_provenance_graph()` — generates a complete provenance graph from a bundle's manifest

Implementations SHOULD call `build_provenance_graph()` when writing a bundle and include the result as `provenance/graph.jsonld`.

---

## Attestation Signing (RECOMMENDED)

Implementations SHOULD sign at minimum the **bundle-level attestation** using Ed25519 keys.

### Why

Cryptographic signatures bind a specific identity to the bundle contents. Even without provider-level signing, a platform or researcher signature on the bundle attestation provides a verifiable assertion that the bundle was produced by a known entity and has not been tampered with.

### How

The `prx_spec.attestation` module provides key generation, signing, and verification:

1. Generate an Ed25519 keypair with `generate_keypair()` (stored at `~/.config/parallect/keys/`)
2. Create an `Attestation` with `type="bundle"` and a `Subject` referencing `manifest.json` with its SHA-256 hash
3. Sign with `sign_attestation(attestation, private_key)`
4. Include the signed attestation in the `attestations/` directory of the bundle

For maximum coverage, implementations MAY also sign individual provider response attestations (`type="provider_response"`) and synthesis attestations (`type="synthesis"`).

### Trust Hierarchy

| Attestation Level | Signer | What It Proves |
|---|---|---|
| Provider response | Provider (first-party) | Provider vouches for its own output |
| Provider response | Platform (second-party) | Aggregator vouches for what it received |
| Synthesis | Platform | Aggregator vouches for its synthesis process |
| Bundle | Platform or Researcher | Someone vouches for the entire package |

Today, only second-party (platform/aggregator) and researcher attestations are practical. First-party provider attestations will become possible when AI providers adopt response signing.
