"""Merge two .prx bundles — claim dedup, conflict detection, evidence relink."""

from __future__ import annotations

from collections import defaultdict
from difflib import SequenceMatcher

from prx_spec.bundle.data import BundleData
from prx_spec.models.evidence import EvidenceEdge, EvidenceGraph
from prx_spec.models.merge import MergeConflict, MergeResult, MergeStats
from prx_spec.models.sources import Source, SourcesRegistry
from prx_spec.models.synthesis import BasicClaim, ClaimsFile, EnhancedClaim


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_SIMILARITY_THRESHOLD = 0.85

# n-gram size for candidate bucketing
_NGRAM_SIZE = 3


def _claim_text(claim: BasicClaim | EnhancedClaim) -> str:
    """Return the best text representation of a claim for comparison."""
    if isinstance(claim, EnhancedClaim) and claim.normalized_content:
        return claim.normalized_content
    return claim.content


def _normalize(text: str) -> str:
    """Lowercase and collapse whitespace for comparison."""
    return " ".join(text.lower().split())


def _ngrams(text: str, n: int = _NGRAM_SIZE) -> set[str]:
    """Extract character n-grams from text."""
    return {text[i : i + n] for i in range(max(len(text) - n + 1, 0))}


def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


class _DedupIndex:
    """Fast claim dedup index using exact-hash + n-gram bucketing.

    Two-tier approach:
    1. Exact match: normalized text hash → O(1) lookup
    2. Near-match: n-gram overlap pre-filter → only run SequenceMatcher
       on candidates sharing enough n-grams (Jaccard > 0.3)
    """

    def __init__(self, threshold: float = _SIMILARITY_THRESHOLD) -> None:
        self.threshold = threshold
        self._exact: dict[str, BasicClaim | EnhancedClaim] = {}
        self._ngram_index: dict[str, list[int]] = defaultdict(list)
        self._claims: list[BasicClaim | EnhancedClaim] = []
        self._normed: list[str] = []
        self._ngram_sets: list[set[str]] = []

    def add(self, claim: BasicClaim | EnhancedClaim) -> None:
        normed = _normalize(_claim_text(claim))
        idx = len(self._claims)
        self._exact[normed] = claim
        self._claims.append(claim)
        self._normed.append(normed)
        grams = _ngrams(normed)
        self._ngram_sets.append(grams)
        for g in grams:
            self._ngram_index[g].append(idx)

    def find_duplicate(
        self, claim: BasicClaim | EnhancedClaim
    ) -> BasicClaim | EnhancedClaim | None:
        """Find the first existing claim that is a near-duplicate, or None."""
        normed = _normalize(_claim_text(claim))

        # Tier 1: exact match
        if normed in self._exact:
            return self._exact[normed]

        # Tier 2: n-gram overlap pre-filter
        query_grams = _ngrams(normed)
        if not query_grams:
            return None

        # Count how many n-grams each candidate shares with the query
        candidate_hits: dict[int, int] = defaultdict(int)
        for g in query_grams:
            for idx in self._ngram_index.get(g, ()):
                candidate_hits[idx] += 1

        # Check candidates with enough n-gram overlap (Jaccard proxy > 0.3)
        min_hits = max(1, int(len(query_grams) * 0.3))
        for idx, hits in candidate_hits.items():
            if hits < min_hits:
                continue
            # Jaccard pre-check to avoid expensive SequenceMatcher
            cand_grams = self._ngram_sets[idx]
            jaccard = hits / (len(query_grams) + len(cand_grams) - hits)
            if jaccard < 0.2:
                continue
            if _similar(normed, self._normed[idx]) >= self.threshold:
                return self._claims[idx]
        return None


def _detect_conflict(
    a: BasicClaim | EnhancedClaim,
    b: BasicClaim | EnhancedClaim,
) -> MergeConflict | None:
    """Detect if two near-duplicate claims actually contradict each other."""
    # If A lists providers contradicting what B says (or vice-versa), flag it.
    a_contra = set(getattr(a, "providers_contradicting", []) or [])
    b_contra = set(getattr(b, "providers_contradicting", []) or [])
    a_support = set(getattr(a, "providers_supporting", []) or [])
    b_support = set(getattr(b, "providers_supporting", []) or [])

    # Contradicts: supporters of one are contradictors of the other.
    if (a_support & b_contra) or (b_support & a_contra):
        return MergeConflict(
            claim_a_id=a.id,
            claim_a_content=a.content,
            claim_b_id=b.id,
            claim_b_content=b.content,
            conflict_type="contradicts",
        )

    # Overlaps: high similarity but not identical — may need manual review.
    sim = _similar(_claim_text(a), _claim_text(b))
    if sim < 0.95:
        return MergeConflict(
            claim_a_id=a.id,
            claim_a_content=a.content,
            claim_b_id=b.id,
            claim_b_content=b.content,
            conflict_type="overlaps",
        )
    return None


def _merge_claim_pair(
    existing: BasicClaim | EnhancedClaim,
    incoming: BasicClaim | EnhancedClaim,
) -> BasicClaim | EnhancedClaim:
    """Merge provider lists of a duplicate claim pair, keeping the richer one."""
    # Union provider lists
    merged_support = list(
        dict.fromkeys(
            (existing.providers_supporting or [])
            + (incoming.providers_supporting or [])
        )
    )
    merged_contra = list(
        dict.fromkeys(
            (existing.providers_contradicting or [])
            + (incoming.providers_contradicting or [])
        )
    )

    # Keep enhanced claim if available, otherwise prefer existing
    if isinstance(existing, EnhancedClaim):
        base = existing
    elif isinstance(incoming, EnhancedClaim):
        base = incoming
    else:
        base = existing
    data = base.model_dump()
    data["providers_supporting"] = merged_support
    data["providers_contradicting"] = merged_contra

    if isinstance(base, EnhancedClaim):
        # Merge evidence_ids too
        all_ev = list(
            dict.fromkeys(
                (getattr(existing, "evidence_ids", None) or [])
                + (getattr(incoming, "evidence_ids", None) or [])
            )
        )
        data["evidence_ids"] = all_ev
        return EnhancedClaim.model_validate(data)
    return BasicClaim.model_validate(data)


# ---------------------------------------------------------------------------
# Source merging
# ---------------------------------------------------------------------------


def _merge_sources(a: list[Source], b: list[Source]) -> list[Source]:
    """Merge two source lists, deduplicating by canonical_id."""
    by_canonical: dict[str, Source] = {}
    for src in a:
        by_canonical[src.canonical_id] = src
    for src in b:
        if src.canonical_id in by_canonical:
            # Merge cited_by_providers
            existing = by_canonical[src.canonical_id]
            merged_providers = list(
                dict.fromkeys(
                    (existing.cited_by_providers or [])
                    + (src.cited_by_providers or [])
                )
            )
            data = existing.model_dump()
            data["cited_by_providers"] = merged_providers
            data["citation_count"] = max(
                existing.citation_count, src.citation_count
            )
            by_canonical[src.canonical_id] = Source.model_validate(data)
        else:
            by_canonical[src.canonical_id] = src
    return list(by_canonical.values())


# ---------------------------------------------------------------------------
# Evidence merging
# ---------------------------------------------------------------------------


def _merge_evidence(
    a: list[EvidenceEdge], b: list[EvidenceEdge]
) -> list[EvidenceEdge]:
    """Merge evidence edges, dedup by id."""
    by_id: dict[str, EvidenceEdge] = {}
    for edge in a:
        by_id[edge.id] = edge
    for edge in b:
        if edge.id not in by_id:
            by_id[edge.id] = edge
    return list(by_id.values())


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def merge_bundles(
    target: BundleData,
    source: BundleData,
    *,
    similarity_threshold: float | None = None,
) -> MergeResult:
    """Merge *source* into *target*, returning a MergeResult.

    Claims are deduplicated by text similarity.  Conflicts are detected but
    left unresolved — callers can inspect ``result.conflicts`` and apply
    resolutions before writing a merged bundle.
    """
    threshold = similarity_threshold if similarity_threshold is not None else _SIMILARITY_THRESHOLD

    target_claims: list[BasicClaim | EnhancedClaim] = list(
        target.claims.claims if target.claims else []
    )
    source_claims: list[BasicClaim | EnhancedClaim] = list(
        source.claims.claims if source.claims else []
    )

    # Build dedup index from target claims
    index = _DedupIndex(threshold=threshold)
    for claim in target_claims:
        index.add(claim)

    merged_claims: list[BasicClaim | EnhancedClaim] = list(target_claims)
    # Map claim ID → position in merged_claims for O(1) lookup after merge
    claim_id_to_idx: dict[str, int] = {c.id: i for i, c in enumerate(merged_claims)}
    conflicts: list[MergeConflict] = []
    dedup_count = 0

    for incoming in source_claims:
        dup = index.find_duplicate(incoming)
        if dup is not None:
            dedup_count += 1
            conflict = _detect_conflict(dup, incoming)
            if conflict is not None:
                conflicts.append(conflict)
            # Merge provider lists even on conflict
            idx = claim_id_to_idx[dup.id]
            merged_claims[idx] = _merge_claim_pair(dup, incoming)
        else:
            merged_claims.append(incoming)

    # Sources
    target_sources = target.sources.sources if target.sources else []
    source_sources = source.sources.sources if source.sources else []
    merged_sources = _merge_sources(target_sources, source_sources)

    # Evidence
    target_evidence = (
        target.evidence_graph.evidence if target.evidence_graph else []
    )
    source_evidence = (
        source.evidence_graph.evidence if source.evidence_graph else []
    )
    merged_evidence = _merge_evidence(target_evidence, source_evidence)

    stats = MergeStats(
        total_claims_a=len(target_claims),
        total_claims_b=len(source_claims),
        deduplicated=dedup_count,
        conflicts_detected=len(conflicts),
        merged_total=len(merged_claims),
    )

    return MergeResult(
        source_bundle_id=source.manifest.id if source.manifest else "",
        target_bundle_id=target.manifest.id if target.manifest else "",
        merged_claims=[c.model_dump() for c in merged_claims],
        conflicts=conflicts,
        merged_sources=[s.model_dump() for s in merged_sources],
        new_evidence_edges=[e.model_dump() for e in merged_evidence],
        stats=stats,
    )


def apply_merge(target: BundleData, result: MergeResult) -> BundleData:
    """Apply a MergeResult to a target BundleData, returning the updated bundle.

    Only applies non-conflicting changes.  Unresolved conflicts are skipped.
    """
    # Rebuild claims
    all_claims = []
    conflict_ids = set()
    for c in result.conflicts:
        if c.resolution == "unresolved":
            conflict_ids.add(c.claim_b_id)

    for claim_dict in result.merged_claims:
        cid = claim_dict.get("id", "")
        if cid in conflict_ids:
            continue
        if "normalized_content" in claim_dict:
            all_claims.append(EnhancedClaim.model_validate(claim_dict))
        else:
            all_claims.append(BasicClaim.model_validate(claim_dict))

    if target.claims:
        target.claims = ClaimsFile(
            extraction_model=target.claims.extraction_model,
            extraction_version=target.claims.extraction_version,
            claims=all_claims,
        )
    else:
        target.claims = ClaimsFile(claims=all_claims)

    # Rebuild sources
    target.sources = SourcesRegistry(
        sources=[Source.model_validate(s) for s in result.merged_sources]
    )

    # Rebuild evidence
    target.evidence_graph = EvidenceGraph(
        evidence=[
            EvidenceEdge.model_validate(e) for e in result.new_evidence_edges
        ]
    )

    return target
