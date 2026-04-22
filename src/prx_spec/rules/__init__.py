"""Declarative rule pack for .prx bundle recommendations.

The YAML catalog (recommendations.yaml) is the shared contract across
implementations — prxhub's TS validator and this module emit the same
rule IDs for the same conditions so users get identical advice from any
surface.

Public API:
  load_rule_pack()      -> RulePack (metadata only)
  run_rules(bundle)     -> list[RuleHit] (metadata + per-rule hits)
  RuleHit.band          -> "warning" | "recommendation"
"""

from __future__ import annotations

from prx_spec.rules.checks import run_rules
from prx_spec.rules.loader import Rule, RulePack, RuleHit, load_rule_pack

__all__ = ["Rule", "RulePack", "RuleHit", "load_rule_pack", "run_rules"]
