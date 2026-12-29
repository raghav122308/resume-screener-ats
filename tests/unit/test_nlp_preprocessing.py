"""Unit tests for text cleaning, tokenization, contact extraction, and PII redaction."""

from __future__ import annotations

import pytest

from resume_screener.nlp.preprocessing import (
    clean_text,
    extract_contact_info,
    extract_top_keywords,
    infer_candidate_name,
    redact_pii,
    tokenize,
)


@pytest.mark.unit
def test_clean_text_removes_urls_and_emails() -> None:
    raw = "Contact: alice@example.com | https://example.com/cv\r\nPython  &  C++!"
    cleaned = clean_text(raw)
    assert "alice@example.com" not in cleaned
    assert "https://" not in cleaned
    assert "python" in cleaned
    assert "c++" in cleaned


@pytest.mark.unit
def test_tokenize_preserves_tech_tokens_and_filters_stopwords() -> None:
    tokens = tokenize("We built CI/CD pipelines with C++, Python, and the R language.")
    assert "ci/cd" in tokens
    assert "c++" in tokens
    assert "python" in tokens
    assert "r" in tokens
    assert "the" not in tokens
    assert "and" not in tokens


@pytest.mark.unit
def test_extract_contact_and_redact_pii() -> None:
    raw = (
        "Priya Nair\n"
        "Email: priya.nair@example.com\n"
        "Phone: +91-00000-00001\n"
        "GitHub: https://github.com/example-priya\n"
        "LinkedIn: https://linkedin.com/in/example-priya\n"
        "Experienced Python engineer."
    )
    contact = extract_contact_info(raw)
    assert contact.email == "priya.nair@example.com"
    assert contact.phone == "+91-00000-00001"
    assert contact.github_url is not None
    assert contact.linkedin_url is not None

    name = infer_candidate_name(raw, "resume_01.txt")
    assert name == "Priya Nair"

    redacted = redact_pii(raw, name, contact)
    assert "priya.nair@example.com" not in redacted
    assert "+91-00000-00001" not in redacted
    assert "Priya Nair" not in redacted
    assert "Python" in redacted


@pytest.mark.unit
def test_infer_candidate_name_falls_back_to_filename() -> None:
    raw = "Resume\nEmail: test@example.com\nSkills: Python"
    assert infer_candidate_name(raw, "dev_patel-cv.txt") == "Dev Patel Cv"


@pytest.mark.unit
def test_extract_top_keywords_ranks_frequency() -> None:
    text = "retrieval retrieval retrieval embeddings embeddings semantic vector sql"
    keywords = extract_top_keywords(text, limit=3)
    assert keywords == ("retrieval", "embeddings", "semantic")
