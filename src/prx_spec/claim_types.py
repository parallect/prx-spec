"""Claim type taxonomy — recommended vocabulary and classification utilities."""

from __future__ import annotations

import re

RECOMMENDED_CLAIM_TYPES: list[str] = [
    "quantitative_finding",
    "null_finding",
    "mechanism",
    "causal_relation",
    "categorical_statement",
    "conditional_hypothesis",
    "definition",
    "comparison",
    "prediction",
    "recommendation",
]

CLAIM_TYPE_DESCRIPTIONS: dict[str, dict[str, str]] = {
    "quantitative_finding": {
        "description": "A claim presenting specific numeric data, measurements, statistics, or quantified results.",
        "example": "Studies show that 73% of enterprises experienced at least one ransomware attack in 2025.",
    },
    "null_finding": {
        "description": "A claim reporting the absence of an effect, no significant difference, or negative results.",
        "example": "No statistically significant difference was found between the control and treatment groups.",
    },
    "mechanism": {
        "description": "A claim describing how a process, system, or phenomenon works at a functional level.",
        "example": "mRNA vaccines work by instructing cells to produce a harmless spike protein that triggers an immune response.",
    },
    "causal_relation": {
        "description": "A claim asserting that one factor directly causes or leads to another outcome.",
        "example": "Prolonged exposure to UV radiation causes DNA damage in skin cells, increasing melanoma risk.",
    },
    "categorical_statement": {
        "description": "A broad assertion classifying or characterizing a subject without quantification.",
        "example": "Large language models are fundamentally statistical pattern matchers.",
    },
    "conditional_hypothesis": {
        "description": "A claim framed as a conditional or hypothetical proposition, often with if/then structure.",
        "example": "If global temperatures rise above 2°C, coral reef ecosystems may collapse irreversibly.",
    },
    "definition": {
        "description": "A claim that defines a term, concept, or framework.",
        "example": "Zero-trust architecture is a security model that requires strict identity verification for every person and device.",
    },
    "comparison": {
        "description": "A claim that compares two or more entities, approaches, or outcomes.",
        "example": "Rust provides stronger memory safety guarantees than C++ through its ownership system.",
    },
    "prediction": {
        "description": "A forward-looking claim about future events, trends, or outcomes.",
        "example": "By 2030, autonomous vehicles are expected to account for 15% of new car sales globally.",
    },
    "recommendation": {
        "description": "A prescriptive claim suggesting a course of action or best practice.",
        "example": "Organizations should implement multi-factor authentication across all critical systems.",
    },
}

# Keyword patterns for heuristic classification (order matters — first match wins)
_CLASSIFICATION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("null_finding", re.compile(
        r"\b(no\s+(significant|statistically|measurable|observable)\s+(difference|effect|impact|correlation|relationship)|"
        r"failed\s+to\s+(find|show|demonstrate|detect)|"
        r"did\s+not\s+(find|show|demonstrate|differ)|"
        r"no\s+evidence\s+(of|for|that)|"
        r"absence\s+of)\b",
        re.IGNORECASE,
    )),
    ("quantitative_finding", re.compile(
        r"(\d+(\.\d+)?\s*%|\b\d+(\.\d+)?\s*(times|fold|x)\b|"
        r"\bp\s*[<>=]\s*0?\.\d+\b|"
        r"\b(percent|percentage|ratio|rate|median|mean|average)\b)",
        re.IGNORECASE,
    )),
    ("definition", re.compile(
        r"\b(is\s+defined\s+as|refers\s+to|is\s+a\s+(concept|term|framework|model|approach|method)|"
        r"can\s+be\s+defined\s+as|means\s+that)\b",
        re.IGNORECASE,
    )),
    ("recommendation", re.compile(
        r"\b(should|must|recommend(ed|s|ation)?|best\s+practice|advise[ds]?|"
        r"it\s+is\s+(important|essential|critical|necessary)\s+to|ought\s+to)\b",
        re.IGNORECASE,
    )),
    ("prediction", re.compile(
        r"\b(by\s+20\d{2}|will\s+(likely|probably|eventually)|"
        r"is\s+expected\s+to|forecast[s]?|project(ed|ions)?|"
        r"in\s+the\s+(coming|next)\s+(years|decades?)|predicted\s+to)\b",
        re.IGNORECASE,
    )),
    ("conditional_hypothesis", re.compile(
        r"\b(if\s+.{5,}\s*,?\s*(then|it|this|there|we)|"
        r"hypothesize[ds]?\s+that|may\s+(result|lead)\s+in|"
        r"could\s+(potentially|possibly)|assuming\s+that)\b",
        re.IGNORECASE,
    )),
    ("causal_relation", re.compile(
        r"\b(causes?|leads?\s+to|results?\s+in|"
        r"due\s+to|because\s+of|driven\s+by|"
        r"contributes?\s+to|triggers?)\b",
        re.IGNORECASE,
    )),
    ("comparison", re.compile(
        r"\b(compared\s+(to|with)|more\s+\w+\s+than|less\s+\w+\s+than|"
        r"\w+er\s+than|outperform[s]?|superior\s+to|inferior\s+to|"
        r"versus|vs\.?|better\s+than|worse\s+than)\b",
        re.IGNORECASE,
    )),
    ("mechanism", re.compile(
        r"\b(works?\s+by|functions?\s+by|operates?\s+by|"
        r"through\s+a\s+(process|mechanism|pathway)|"
        r"by\s+(inhibiting|activating|modulating|binding|blocking))\b",
        re.IGNORECASE,
    )),
    ("categorical_statement", re.compile(
        r"\b(is\s+(a|an|the)\s+\w+|are\s+(fundamentally|essentially|primarily|generally)|"
        r"all\s+\w+\s+are|represents?\s+a)\b",
        re.IGNORECASE,
    )),
]


def classify_claim_type(content: str) -> str:
    """Suggest a claim type based on keyword heuristics.

    This is a lightweight utility for basic classification without LLM calls.
    Returns a recommended claim type string, defaulting to ``categorical_statement``
    when no strong signal is detected.
    """
    for claim_type, pattern in _CLASSIFICATION_PATTERNS:
        if pattern.search(content):
            return claim_type
    return "categorical_statement"


LLM_CLASSIFICATION_PROMPT: str = """Classify the following claim into one of the recommended claim types.

## Recommended Claim Types

1. **quantitative_finding** — A claim presenting specific numeric data, measurements, statistics, or quantified results.
   Example: "Studies show that 73% of enterprises experienced at least one ransomware attack in 2025."

2. **null_finding** — A claim reporting the absence of an effect, no significant difference, or negative results.
   Example: "No statistically significant difference was found between the control and treatment groups."

3. **mechanism** — A claim describing how a process, system, or phenomenon works at a functional level.
   Example: "mRNA vaccines work by instructing cells to produce a harmless spike protein that triggers an immune response."

4. **causal_relation** — A claim asserting that one factor directly causes or leads to another outcome.
   Example: "Prolonged exposure to UV radiation causes DNA damage in skin cells, increasing melanoma risk."

5. **categorical_statement** — A broad assertion classifying or characterizing a subject without quantification.
   Example: "Large language models are fundamentally statistical pattern matchers."

6. **conditional_hypothesis** — A claim framed as a conditional or hypothetical proposition, often with if/then structure.
   Example: "If global temperatures rise above 2°C, coral reef ecosystems may collapse irreversibly."

7. **definition** — A claim that defines a term, concept, or framework.
   Example: "Zero-trust architecture is a security model that requires strict identity verification for every person and device."

8. **comparison** — A claim that compares two or more entities, approaches, or outcomes.
   Example: "Rust provides stronger memory safety guarantees than C++ through its ownership system."

9. **prediction** — A forward-looking claim about future events, trends, or outcomes.
   Example: "By 2030, autonomous vehicles are expected to account for 15% of new car sales globally."

10. **recommendation** — A prescriptive claim suggesting a course of action or best practice.
    Example: "Organizations should implement multi-factor authentication across all critical systems."

## Instructions

- Return ONLY the claim type string (e.g., "quantitative_finding").
- If the claim does not fit any standard type, you may use a custom type prefixed with "x-" (e.g., "x-anecdote").
- Choose the MOST SPECIFIC type that applies.

## Claim to Classify

"{claim_content}"

## Classification
"""
