"""ATS-style keyword scoring.

Real ATS platforms (Workday, Taleo, Greenhouse, iCIMS, etc.) primarily rank
resumes by keyword/skill overlap with the job description, not deep semantic
understanding. This module reproduces that behavior deterministically:

1. Tokenize resume + job description.
2. Drop stopwords / punctuation / pure numbers.
3. Weight job-description keywords by frequency (words mentioned more often in
   the JD are assumed more important).
4. Score = (weight of matched keywords) / (weight of all JD keywords) * 100.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "if", "then", "else", "for", "to",
    "of", "in", "on", "at", "by", "with", "about", "as", "is", "are", "was",
    "were", "be", "been", "being", "this", "that", "these", "those", "it",
    "its", "we", "you", "your", "our", "their", "they", "he", "she", "his",
    "her", "will", "would", "should", "can", "could", "may", "might", "must",
    "have", "has", "had", "do", "does", "did", "not", "no", "so", "than",
    "too", "very", "just", "also", "into", "such", "which", "who", "whom",
    "what", "when", "where", "why", "how", "all", "any", "both", "each",
    "few", "more", "most", "other", "some", "own", "same", "from", "up",
    "down", "out", "off", "over", "under", "again", "further", "once",
    "here", "there", "s", "t", "don", "now", "job", "role", "position",
    "company", "team", "work", "working", "years", "year", "including",
    "etc", "eg", "ie", "per", "within", "across",
    # Contraction remnants left behind once apostrophes are stripped
    # (e.g. "we're" -> "we" + "re", "you'll" -> "you" + "ll").
    "re", "ll", "ve", "d", "m", "won", "isn", "aren", "wasn", "weren",
    "hasn", "haven", "hadn", "doesn", "didn", "couldn", "wouldn",
    "shouldn", "shan", "needn", "mustn",
    # Generic JD boilerplate that isn't a meaningful skill/keyword on its own.
    "strong", "looking", "join", "closely", "familiarity", "welcome",
    "ready", "great", "excellent", "ability", "opportunity", "environment",
    "experience", "responsibilities", "requirements",
}

# Multi-word technical/skill phrases we want to keep intact rather than
# shredding into separate tokens (extend this list as needed).
KNOWN_PHRASES = [
    "machine learning", "deep learning", "natural language processing",
    "computer vision", "data structures", "object oriented", "rest api",
    "restful api", "ci/cd", "unit testing", "test driven development",
    "project management", "agile", "scrum", "version control", "cloud computing",
    "software engineering", "full stack", "front end", "back end",
    "product management", "user experience", "user interface",
]

_WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9+#\-]*")


def _normalize(text: str) -> str:
    return text.lower()


def _extract_phrases(text: str) -> list[str]:
    """Pull out known multi-word phrases so they count as single keywords."""
    found = []
    norm = _normalize(text)
    for phrase in KNOWN_PHRASES:
        if phrase in norm:
            found.append(phrase.replace(" ", "_"))
    return found


def tokenize(text: str) -> list[str]:
    """Tokenize text into lowercase keyword tokens, phrases kept intact."""
    phrases = _extract_phrases(text)
    words = [w.lower() for w in _WORD_RE.findall(text)]
    tokens = [w for w in words if w not in STOPWORDS and len(w) > 1]
    return tokens + phrases


def keyword_weights(text: str, top_n: int | None = None) -> Counter:
    """Return a Counter of keyword -> frequency weight for a text."""
    tokens = tokenize(text)
    counts = Counter(tokens)
    if top_n:
        return Counter(dict(counts.most_common(top_n)))
    return counts


@dataclass
class ATSResult:
    score: float
    passed: bool
    threshold: float
    matched_keywords: list[str] = field(default_factory=list)
    missing_keywords: list[str] = field(default_factory=list)
    jd_keyword_weights: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "score": round(self.score, 2),
            "passed": self.passed,
            "threshold": self.threshold,
            "matched_keywords": self.matched_keywords,
            "missing_keywords": self.missing_keywords,
        }


def check_ats(resume_text: str, jd_text: str, threshold: float = 70.0,
              top_n_keywords: int = 40) -> ATSResult:
    """Score a resume against a job description like an ATS keyword filter would."""
    jd_weights = keyword_weights(jd_text, top_n=top_n_keywords)
    resume_tokens = set(tokenize(resume_text))

    total_weight = sum(jd_weights.values()) or 1
    matched_weight = 0
    matched, missing = [], []

    for kw, weight in jd_weights.items():
        if kw in resume_tokens:
            matched_weight += weight
            matched.append(kw)
        else:
            missing.append(kw)

    score = (matched_weight / total_weight) * 100
    # Rank missing keywords by importance (highest weight first) for tailoring.
    missing.sort(key=lambda k: jd_weights[k], reverse=True)
    matched.sort(key=lambda k: jd_weights[k], reverse=True)

    return ATSResult(
        score=score,
        passed=score >= threshold,
        threshold=threshold,
        matched_keywords=matched,
        missing_keywords=missing,
        jd_keyword_weights=dict(jd_weights),
    )
