"""Check implementations for the recommendations rule pack.

Each check is a small pure function over BundleData that yields RuleHits.
The metadata (band, message, category) lives in recommendations.yaml —
checks here only decide *whether* a rule fires and on *which subject*.

prxhub's TS validator implements the same rule IDs in TypeScript; this
module is the Python reference implementation.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from prx_spec.bundle.data import BundleData
from prx_spec.rules.loader import RuleHit, load_rule_pack


KEBAB_ID_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
MIN_ID_LEN = 3
MAX_ID_LEN = 60
MIN_SYNTHESIS_CHARS = 400
MIN_QUOTE_CHARS = 20
MAX_QUOTE_CHARS = 200
MIN_SOURCE_TITLE_CHARS = 8
MIN_QUERY_WORDS = 8


def _is_kebab(value: str) -> bool:
    if not (MIN_ID_LEN <= len(value) <= MAX_ID_LEN):
        return False
    return bool(KEBAB_ID_PATTERN.match(value))


def _extra(model, key: str):
    """Pydantic models with model_config(extra='allow') expose extras via
    model_dump() but not as attrs. This helper reads them uniformly."""
    if hasattr(model, key):
        v = getattr(model, key)
        if v is not None:
            return v
    extras = getattr(model, "__pydantic_extra__", None) or {}
    return extras.get(key)


def run_rules(bundle: BundleData) -> list[tuple[RuleHit, str]]:
    """Run every registered rule against `bundle`.

    Returns a list of (RuleHit, band) tuples so the validator caller can
    partition into warnings vs recommendations without re-reading the pack.
    """
    pack = load_rule_pack()
    out: list[tuple[RuleHit, str]] = []

    for hit in _check_naming(bundle):
        rule = pack.rules.get(hit.rule_id)
        if rule:
            out.append((hit, rule.band))

    for hit in _check_optional_fields(bundle):
        rule = pack.rules.get(hit.rule_id)
        if rule:
            out.append((hit, rule.band))

    for hit in _check_content(bundle):
        rule = pack.rules.get(hit.rule_id)
        if rule:
            out.append((hit, rule.band))

    for hit in _check_coverage(bundle):
        rule = pack.rules.get(hit.rule_id)
        if rule:
            out.append((hit, rule.band))

    for hit in _check_query(bundle):
        rule = pack.rules.get(hit.rule_id)
        if rule:
            out.append((hit, rule.band))

    return out


# ── Naming ──────────────────────────────────────────────────────────

def _check_naming(bundle: BundleData) -> Iterator[RuleHit]:
    if bundle.claims:
        for claim in bundle.claims.claims:
            if not _is_kebab(claim.id):
                yield RuleHit("naming.claim-id-kebab-case", subject=f"claim '{claim.id}'")
    if bundle.sources:
        for src in bundle.sources.sources:
            if not _is_kebab(src.id):
                yield RuleHit("naming.source-id-kebab-case", subject=f"source '{src.id}'")


# ── Optional fields ────────────────────────────────────────────────

def _check_optional_fields(bundle: BundleData) -> Iterator[RuleHit]:
    m = bundle.manifest

    if not m.producer or not m.producer.name:
        yield RuleHit("optional_field.producer-name", subject="manifest")

    if not m.tags:
        yield RuleHit("optional_field.bundle-tags", subject="manifest")

    if bundle.sources:
        for src in bundle.sources.sources:
            if not _extra(src, "publisher"):
                yield RuleHit(
                    "optional_field.source-publisher", subject=f"source '{src.id}'"
                )
            if not _extra(src, "accessed_at"):
                yield RuleHit(
                    "optional_field.source-accessed-at", subject=f"source '{src.id}'"
                )
            if not _extra(src, "license"):
                yield RuleHit(
                    "optional_field.source-license", subject=f"source '{src.id}'"
                )

    if bundle.claims:
        for claim in bundle.claims.claims:
            if not _extra(claim, "prose_span"):
                yield RuleHit(
                    "optional_field.claim-prose-span", subject=f"claim '{claim.id}'"
                )


# ── Content quality ────────────────────────────────────────────────

def _check_content(bundle: BundleData) -> Iterator[RuleHit]:
    if bundle.synthesis_md and len(bundle.synthesis_md) < MIN_SYNTHESIS_CHARS:
        yield RuleHit(
            "content.synthesis-min-length",
            subject="synthesis",
            detail=f"{len(bundle.synthesis_md)} chars",
        )

    if bundle.evidence_graph:
        for edge in bundle.evidence_graph.evidence:
            if edge.snippet is None:
                continue
            n = len(edge.snippet)
            if n < MIN_QUOTE_CHARS or n > MAX_QUOTE_CHARS:
                yield RuleHit(
                    "content.evidence-quote-length",
                    subject=f"evidence '{edge.id}'",
                    detail=f"{n} chars",
                )

    if bundle.claims:
        for claim in bundle.claims.claims:
            text = claim.content.strip()
            # Heuristic: more than one sentence-ending punctuation followed
            # by whitespace+uppercase is a likely compound claim.
            sentences = re.findall(r"[.!?]\s+[A-Z]", text)
            if len(sentences) >= 2:
                yield RuleHit(
                    "content.claim-single-assertion",
                    subject=f"claim '{claim.id}'",
                    detail="appears to contain multiple assertions",
                )

    if bundle.sources:
        for src in bundle.sources.sources:
            if src.title and len(src.title.strip()) < MIN_SOURCE_TITLE_CHARS:
                yield RuleHit(
                    "content.source-title-min-length",
                    subject=f"source '{src.id}'",
                    detail=f"title '{src.title}'",
                )


# ── Coverage ──────────────────────────────────────────────────────

def _check_coverage(bundle: BundleData) -> Iterator[RuleHit]:
    if bundle.claims and bundle.evidence_graph:
        cited_claim_ids = {edge.claim_id for edge in bundle.evidence_graph.evidence}
        for claim in bundle.claims.claims:
            if claim.id not in cited_claim_ids:
                yield RuleHit(
                    "coverage.claim-has-source", subject=f"claim '{claim.id}'"
                )

    if bundle.sources and bundle.evidence_graph:
        referenced = {edge.source_id for edge in bundle.evidence_graph.evidence}
        for src in bundle.sources.sources:
            if src.id not in referenced:
                yield RuleHit(
                    "coverage.source-referenced", subject=f"source '{src.id}'"
                )

    if bundle.sources:
        publishers = set()
        for src in bundle.sources.sources:
            pub = _extra(src, "publisher") or src.domain
            if pub:
                publishers.add(pub)
        if len(publishers) < 2:
            yield RuleHit(
                "coverage.multi-publisher",
                subject="manifest",
                detail=f"only {len(publishers)} distinct publisher(s)",
            )

    if bundle.claims and bundle.synthesis_md:
        total = len(bundle.claims.claims)
        if total > 0:
            referenced = sum(
                1
                for claim in bundle.claims.claims
                if claim.id in bundle.synthesis_md
                or claim.content[:60].strip() in bundle.synthesis_md
            )
            if referenced / total < 0.5:
                yield RuleHit(
                    "coverage.synthesis-references-claims",
                    subject="synthesis",
                    detail=f"{referenced}/{total} claims referenced",
                )


# ── Query specificity ─────────────────────────────────────────────

def _check_query(bundle: BundleData) -> Iterator[RuleHit]:
    q = bundle.manifest.query or ""
    word_count = len(q.split())
    if word_count < MIN_QUERY_WORDS:
        yield RuleHit(
            "query_specificity.word-count",
            subject="manifest.query",
            detail=f"{word_count} word(s)",
        )
