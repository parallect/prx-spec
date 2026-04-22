"""YAML loader for the recommendations rule pack.

The loader parses `recommendations.yaml` at import time (cached) and
exposes:
  - Rule: metadata for a single rule (id, band, category, message).
  - RulePack: the parsed pack (version + dict[id -> Rule]).
  - RuleHit: one emission from a check function.
  - load_rule_pack(): return the cached pack.

Intentionally minimal — no check logic here. See checks.py for that.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Literal

import yaml


Band = Literal["warning", "recommendation"]
Category = Literal[
    "naming", "optional_field", "content", "coverage", "query_specificity"
]


@dataclass(frozen=True)
class Rule:
    """Metadata for a single rule. Parsed from recommendations.yaml."""

    id: str
    band: Band
    category: Category
    applies_to: str
    message: str


@dataclass(frozen=True)
class RulePack:
    """Parsed rule pack. `rules` is keyed by rule.id."""

    version: int
    rules: dict[str, Rule]

    def by_category(self, category: Category) -> list[Rule]:
        return [r for r in self.rules.values() if r.category == category]


@dataclass(frozen=True)
class RuleHit:
    """One hit from a check function. Subject is a short, human-meaningful
    identifier for the offending item — typically a claim ID, source ID,
    or a field path like 'synthesis'. Composed into the validator output
    as `message: str` with the subject prepended."""

    rule_id: str
    subject: str
    detail: str = ""

    def format(self, rule: Rule) -> str:
        """Render as a user-facing string: '[rule-id] subject — message (detail)'."""
        base = f"[{rule.id}] {self.subject}: {rule.message.strip()}"
        if self.detail:
            return f"{base} ({self.detail})"
        return base


@lru_cache(maxsize=1)
def load_rule_pack() -> RulePack:
    """Parse recommendations.yaml once and cache.

    The YAML is packaged with prx_spec so it's available via importlib
    regardless of how the wheel was installed.
    """
    raw = files("prx_spec.rules").joinpath("recommendations.yaml").read_text("utf-8")
    parsed = yaml.safe_load(raw)
    version = int(parsed.get("version", 0))
    rules: dict[str, Rule] = {}
    for r in parsed.get("rules", []):
        rule = Rule(
            id=r["id"],
            band=r["band"],
            category=r["category"],
            applies_to=r["applies_to"],
            message=r["message"].strip(),
        )
        if rule.id in rules:
            raise ValueError(f"Duplicate rule id in recommendations.yaml: {rule.id}")
        rules[rule.id] = rule
    return RulePack(version=version, rules=rules)
