"""Tests for claim type taxonomy — vocabulary, descriptions, and classification."""

import pytest

from prx_spec.claim_types import (
    CLAIM_TYPE_DESCRIPTIONS,
    LLM_CLASSIFICATION_PROMPT,
    RECOMMENDED_CLAIM_TYPES,
    classify_claim_type,
)


class TestRecommendedClaimTypes:
    def test_exactly_ten_types(self):
        assert len(RECOMMENDED_CLAIM_TYPES) == 10

    def test_all_types_have_descriptions(self):
        for ct in RECOMMENDED_CLAIM_TYPES:
            assert ct in CLAIM_TYPE_DESCRIPTIONS, f"Missing description for {ct}"

    def test_all_descriptions_have_required_keys(self):
        for ct, info in CLAIM_TYPE_DESCRIPTIONS.items():
            assert "description" in info, f"{ct} missing 'description'"
            assert "example" in info, f"{ct} missing 'example'"
            assert len(info["description"]) > 10, f"{ct} description too short"
            assert len(info["example"]) > 10, f"{ct} example too short"

    def test_no_extra_descriptions(self):
        """Every key in CLAIM_TYPE_DESCRIPTIONS should be a recommended type."""
        for ct in CLAIM_TYPE_DESCRIPTIONS:
            assert ct in RECOMMENDED_CLAIM_TYPES, f"Extra description for {ct}"


class TestClassifyClaimType:
    def test_quantitative_finding(self):
        assert classify_claim_type("Studies show that 73% of companies were affected.") == "quantitative_finding"

    def test_null_finding(self):
        assert classify_claim_type("No significant difference was found between the groups.") == "null_finding"

    def test_mechanism(self):
        assert classify_claim_type("The enzyme works by breaking down proteins.") == "mechanism"

    def test_causal_relation(self):
        assert classify_claim_type("Smoking causes lung cancer.") == "causal_relation"

    def test_definition(self):
        assert classify_claim_type("A firewall is defined as a network security device.") == "definition"

    def test_comparison(self):
        assert classify_claim_type("Python is slower than C++ for compute-intensive tasks.") == "comparison"

    def test_prediction(self):
        assert classify_claim_type("By 2030, electric vehicles will dominate the market.") == "prediction"

    def test_recommendation(self):
        assert classify_claim_type("Organizations should implement zero-trust security.") == "recommendation"

    def test_conditional_hypothesis(self):
        assert classify_claim_type("If temperatures rise above 3°C, then sea levels will increase dramatically.") == "conditional_hypothesis"

    def test_fallback_to_categorical(self):
        assert classify_claim_type("The sky appears blue on clear days.") == "categorical_statement"


class TestLLMClassificationPrompt:
    def test_prompt_is_string(self):
        assert isinstance(LLM_CLASSIFICATION_PROMPT, str)

    def test_prompt_contains_placeholder(self):
        assert "{claim_content}" in LLM_CLASSIFICATION_PROMPT

    def test_prompt_contains_all_types(self):
        for ct in RECOMMENDED_CLAIM_TYPES:
            assert ct in LLM_CLASSIFICATION_PROMPT, f"Prompt missing type {ct}"

    def test_prompt_mentions_x_prefix(self):
        assert "x-" in LLM_CLASSIFICATION_PROMPT

    def test_prompt_has_examples(self):
        # Each type should have an example in the prompt
        assert LLM_CLASSIFICATION_PROMPT.count("Example:") == 10
