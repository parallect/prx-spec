"""Tests for docs/best-practices.md — ensures the document exists, covers key sections, and uses RFC 2119 language."""

from pathlib import Path

import pytest

DOCS_DIR = Path(__file__).resolve().parent.parent / "docs"
BEST_PRACTICES = DOCS_DIR / "best-practices.md"


@pytest.fixture
def best_practices_content() -> str:
    """Load the best practices document content."""
    assert BEST_PRACTICES.exists(), f"Expected {BEST_PRACTICES} to exist"
    return BEST_PRACTICES.read_text(encoding="utf-8")


class TestBestPracticesDocExists:
    """Verify the document exists and is non-trivial."""

    def test_file_exists(self):
        assert BEST_PRACTICES.exists(), "docs/best-practices.md must exist"

    def test_file_is_not_empty(self, best_practices_content: str):
        assert len(best_practices_content.strip()) > 500, (
            "docs/best-practices.md should be a substantial document"
        )


class TestBestPracticesSections:
    """Verify all required sections are present."""

    def test_has_response_hashing_section(self, best_practices_content: str):
        assert "Response Hashing" in best_practices_content

    def test_has_claim_type_section(self, best_practices_content: str):
        assert "Claim Type Classification" in best_practices_content

    def test_has_provenance_section(self, best_practices_content: str):
        assert "Provenance Graph" in best_practices_content

    def test_has_attestation_signing_section(self, best_practices_content: str):
        assert "Attestation Signing" in best_practices_content


class TestRFC2119Language:
    """Verify the document uses RFC 2119 keywords."""

    def test_uses_should(self, best_practices_content: str):
        assert "SHOULD" in best_practices_content

    def test_uses_recommended(self, best_practices_content: str):
        assert "RECOMMENDED" in best_practices_content

    def test_references_rfc2119(self, best_practices_content: str):
        assert "RFC 2119" in best_practices_content


class TestResponseHashingContent:
    """Verify the response hashing section covers required topics."""

    def test_mentions_sha256(self, best_practices_content: str):
        assert "SHA-256" in best_practices_content

    def test_mentions_input_report_hashes(self, best_practices_content: str):
        assert "input_report_hashes" in best_practices_content

    def test_mentions_chain_of_custody(self, best_practices_content: str):
        assert "chain of custody" in best_practices_content

    def test_mentions_second_party(self, best_practices_content: str):
        assert "second-party" in best_practices_content

    def test_has_python_example(self, best_practices_content: str):
        assert "hashlib.sha256" in best_practices_content

    def test_has_typescript_example(self, best_practices_content: str):
        assert "createHash" in best_practices_content

    def test_mentions_hex_encoding(self, best_practices_content: str):
        assert "hex" in best_practices_content.lower()
