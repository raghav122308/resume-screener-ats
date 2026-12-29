"""Text normalization, tokenization, contact extraction, and PII redaction."""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from resume_screener.models import ContactInfo

STOP_WORDS: frozenset[str] = frozenset(
    {
        "a",
        "about",
        "above",
        "after",
        "again",
        "against",
        "all",
        "am",
        "an",
        "and",
        "any",
        "are",
        "as",
        "at",
        "be",
        "because",
        "been",
        "before",
        "being",
        "below",
        "between",
        "both",
        "but",
        "by",
        "can",
        "could",
        "did",
        "do",
        "does",
        "doing",
        "down",
        "during",
        "each",
        "few",
        "for",
        "from",
        "further",
        "had",
        "has",
        "have",
        "having",
        "he",
        "her",
        "here",
        "hers",
        "herself",
        "him",
        "himself",
        "his",
        "how",
        "i",
        "if",
        "in",
        "into",
        "is",
        "it",
        "its",
        "itself",
        "just",
        "me",
        "more",
        "most",
        "my",
        "myself",
        "no",
        "nor",
        "not",
        "now",
        "of",
        "off",
        "on",
        "once",
        "only",
        "or",
        "other",
        "our",
        "ours",
        "ourselves",
        "out",
        "over",
        "own",
        "role",
        "same",
        "she",
        "should",
        "so",
        "some",
        "such",
        "team",
        "than",
        "that",
        "the",
        "their",
        "theirs",
        "them",
        "themselves",
        "then",
        "there",
        "these",
        "they",
        "this",
        "those",
        "through",
        "to",
        "too",
        "under",
        "until",
        "up",
        "using",
        "very",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "while",
        "who",
        "whom",
        "why",
        "will",
        "with",
        "would",
        "work",
        "working",
        "years",
        "year",
        "you",
        "your",
        "yours",
        "experience",
        "including",
        "strong",
        "skills",
        "ability",
        "building",
        "built",
        "related",
        "plus",
        "preferred",
        "required",
        "qualifications",
        "must",
        "hands",
    }
)

_WHITESPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9+#._/-]*")
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?<!\w)(?:\+?\d[\d\s\-()]{7,}\d)(?!\w)")
_LINKEDIN_RE = re.compile(
    r"(?:https?://)?(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?",
    re.IGNORECASE,
)
_GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9_-]+/?", re.IGNORECASE)
_URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
_HEADER_SKIP_WORDS: frozenset[str] = frozenset(
    {"resume", "cv", "curriculum", "vitae", "summary", "profile", "email", "phone", "github"}
)


def clean_text(text: str) -> str:
    """Normalize line endings, lowercase, and collapse redundant whitespace."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = _EMAIL_RE.sub(" ", normalized)
    normalized = _URL_RE.sub(" ", normalized)
    normalized = re.sub(r"[^A-Za-z0-9+#./\-\s]", " ", normalized)
    return _WHITESPACE_RE.sub(" ", normalized).strip().lower()


def tokenize(text: str, remove_stopwords: bool = True) -> list[str]:
    """Split text into normalized tokens while preserving tech symbols like C++ and CI/CD."""
    tokens = [match.group(0).strip("._/-").lower() for match in _TOKEN_RE.finditer(text)]
    filtered = [tok for tok in tokens if len(tok) > 1 or tok in {"c", "r"}]
    if remove_stopwords:
        filtered = [tok for tok in filtered if tok not in STOP_WORDS]
    return filtered


def extract_contact_info(text: str) -> ContactInfo:
    """Extract email, phone, LinkedIn, and GitHub contact details if present."""
    email_match = _EMAIL_RE.search(text)
    phone_match = _PHONE_RE.search(text)
    linkedin_match = _LINKEDIN_RE.search(text)
    github_match = _GITHUB_RE.search(text)
    return ContactInfo(
        email=email_match.group(0) if email_match else None,
        phone=phone_match.group(0).strip() if phone_match else None,
        linkedin_url=linkedin_match.group(0) if linkedin_match else None,
        github_url=github_match.group(0) if github_match else None,
    )


def infer_candidate_name(text: str, filename: str) -> str:
    """Infer a display name from the top resume line, falling back to filename stem."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in lines[:5]:
        if ":" in line or "@" in line or "http" in line.lower():
            continue
        words = line.split()
        if 2 <= len(words) <= 4 and all(
            word.replace("-", "").replace(".", "").isalpha() for word in words
        ):
            lowered = {w.lower() for w in words}
            if not (lowered & _HEADER_SKIP_WORDS):
                return " ".join(words).title()

    stem = Path(filename).stem.replace("_", " ").replace("-", " ")
    cleaned_stem = _WHITESPACE_RE.sub(" ", stem).strip()
    return cleaned_stem.title() if cleaned_stem else "Candidate"


def redact_pii(text: str, candidate_name: str, contact: ContactInfo) -> str:
    """Mask personal name, email, phone, and profile URLs for blind screening mode."""
    redacted = _EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    redacted = _LINKEDIN_RE.sub("[REDACTED_PROFILE]", redacted)
    redacted = _GITHUB_RE.sub("[REDACTED_PROFILE]", redacted)
    redacted = _PHONE_RE.sub("[REDACTED_PHONE]", redacted)

    if contact.email:
        redacted = redacted.replace(contact.email, "[REDACTED_EMAIL]")
    if contact.phone:
        redacted = redacted.replace(contact.phone, "[REDACTED_PHONE]")

    if candidate_name and len(candidate_name) >= 3:
        name_pattern = re.compile(re.escape(candidate_name), re.IGNORECASE)
        redacted = name_pattern.sub("[REDACTED_CANDIDATE]", redacted)
        for token in candidate_name.split():
            if len(token) >= 4:
                redacted = re.sub(
                    rf"\b{re.escape(token)}\b",
                    "[REDACTED]",
                    redacted,
                    flags=re.IGNORECASE,
                )
    return redacted


def extract_top_keywords(text: str, limit: int = 20) -> tuple[str, ...]:
    """Extract highest-frequency non-stopword domain keywords from text."""
    tokens = [tok for tok in tokenize(text, remove_stopwords=True) if len(tok) >= 3]
    filtered = [tok for tok in tokens if not tok.isdigit()]
    counts = Counter(filtered)
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return tuple(word for word, _ in ranked[:limit])
