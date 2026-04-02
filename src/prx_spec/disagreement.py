"""Disagreement and divergence scoring for .prx bundles.

Analyzes claims data to compute how much providers diverge in their findings.
The primary metric is *divergence* (providers finding different things) rather
than *contradiction* (providers explicitly disagreeing), since real-world data
shows explicit contradictions are rare while unique-per-provider findings are
the norm (typically 80-95% of claims are unique to one provider).
"""

from __future__ import annotations

from dataclasses import dataclass

from prx_spec.bundle.data import BundleData


@dataclass
class DisagreementResult:
    """Disagreement and divergence metrics for a bundle."""

    divergence_score: float  # 0.0-1.0: fraction of claims unique to one provider
    total_claims: int
    unique_claims: int  # claims found by only one provider
    shared_claims: int  # claims found by 2+ providers
    contested_claims: int  # claims with explicit contradictions
    provider_unique_counts: dict[str, int]  # per-provider unique finding count
    key_disagreement: str | None  # 1-sentence summary of most interesting finding


def compute_disagreement(bundle: BundleData) -> DisagreementResult:
    """Compute divergence and disagreement metrics from a bundle's claims.

    The divergence_score measures what fraction of claims are unique to a
    single provider. Higher = providers found more different things. A score
    of 0.85 means "you'd miss 85% of findings by using only one AI."

    Returns a DisagreementResult with all metrics. Returns a result with
    zero scores if the bundle has no claims.
    """
    if not bundle.claims or not bundle.claims.claims:
        return DisagreementResult(
            divergence_score=0.0,
            total_claims=0,
            unique_claims=0,
            shared_claims=0,
            contested_claims=0,
            provider_unique_counts={},
            key_disagreement=None,
        )

    claims = bundle.claims.claims
    total = len(claims)
    unique_claims = 0
    shared_claims = 0
    contested_claims = 0
    provider_unique_counts: dict[str, int] = {}
    best_contested_claim = None
    best_contested_score = -1.0

    for claim in claims:
        supporting = set(claim.providers_supporting or [])
        contradicting = set(claim.providers_contradicting or [])
        all_providers = supporting | contradicting

        if len(all_providers) <= 1:
            unique_claims += 1
            # Track which provider found this unique claim
            if all_providers:
                p = next(iter(all_providers))
                provider_unique_counts[p] = provider_unique_counts.get(p, 0) + 1
        else:
            shared_claims += 1

        # Count explicit contradictions (excluding self-contradictions where
        # the same provider appears in both lists)
        real_contradictions = contradicting - supporting
        if real_contradictions:
            contested_claims += 1
            # Score: fraction of involved providers that contradict
            score = len(real_contradictions) / max(len(all_providers), 1)
            if score > best_contested_score:
                best_contested_score = score
                best_contested_claim = claim

    divergence_score = unique_claims / total if total > 0 else 0.0

    # Build the key disagreement summary
    key_disagreement = None
    if best_contested_claim:
        supporting = set(best_contested_claim.providers_supporting or [])
        contradicting = set(best_contested_claim.providers_contradicting or [])
        real_contra = contradicting - supporting
        content_preview = best_contested_claim.content[:150]
        key_disagreement = (
            f"{', '.join(sorted(supporting))} support while "
            f"{', '.join(sorted(real_contra))} contradict: "
            f'"{content_preview}"'
        )
    elif unique_claims > 0 and provider_unique_counts:
        # No contradictions, but high divergence is still interesting
        top_provider = max(provider_unique_counts, key=provider_unique_counts.get)
        top_count = provider_unique_counts[top_provider]
        key_disagreement = (
            f"{top_provider} found {top_count} findings that no other provider discovered "
            f"({top_count * 100 // total}% of all claims)"
        )

    return DisagreementResult(
        divergence_score=round(divergence_score, 4),
        total_claims=total,
        unique_claims=unique_claims,
        shared_claims=shared_claims,
        contested_claims=contested_claims,
        provider_unique_counts=provider_unique_counts,
        key_disagreement=key_disagreement,
    )
