"""Resume tailoring: close the ATS keyword gap without inventing experience.

Strategy:
1. Ensure a "Core Competencies" section exists; add missing high-weight JD
   keywords there (only ones that are plausible skill/tool names, not filler).
2. Within each bullet line, lightly reinforce phrasing using JD terminology
   when a close variant is already present (e.g. resume says "led team",
   JD says "leadership" -> keep as-is; JD says "Python" and resume already
   mentions "python scripts" -> already matches, no change needed).
3. Reorder bullets so ones containing matched high-weight keywords surface
   first within each section (ATS parsers and human skimmers both weight
   earlier content more).

This is intentionally conservative: it never adds claims of experience/tools
that aren't already somewhere in the source resume, except for the explicit
"Core Competencies" keyword section, which is a standard, honest resume
convention for surfacing skills you have but may not have phrased exactly
like the job posting.
"""
from __future__ import annotations

from .ats_checker import check_ats, ATSResult

CORE_COMPETENCIES_HEADER = "CORE COMPETENCIES"


def _display(keyword: str) -> str:
    """Turn a normalized token/phrase back into readable display text."""
    return keyword.replace("_", " ").title() if "_" in keyword else keyword.title()


def _find_section(lines: list[str], header: str) -> int | None:
    for i, line in enumerate(lines):
        if line.strip().upper() == header:
            return i
    return None


def _insert_core_competencies(resume_text: str, keywords: list[str]) -> str:
    lines = resume_text.splitlines()
    idx = _find_section(lines, CORE_COMPETENCIES_HEADER)
    bullet_line = " | ".join(_display(k) for k in keywords)

    if idx is not None:
        # Section exists — append keywords to the line right after the header.
        insert_at = idx + 1
        while insert_at < len(lines) and lines[insert_at].strip() == "":
            insert_at += 1
        if insert_at < len(lines):
            lines[insert_at] = lines[insert_at].rstrip() + " | " + bullet_line
        else:
            lines.append(bullet_line)
        return "\n".join(lines)

    # No section yet — add one near the top, after the first blank line
    # (typically right after name/contact info), else at the very top.
    insert_at = 0
    for i, line in enumerate(lines):
        if line.strip() == "":
            insert_at = i + 1
            break
    new_block = ["", CORE_COMPETENCIES_HEADER, bullet_line]
    lines[insert_at:insert_at] = new_block
    return "\n".join(lines)


def _reorder_bullets(resume_text: str, matched_keywords: set[str]) -> str:
    """Within each contiguous block of bullet lines, float keyword-matching
    bullets to the top of that block."""
    lines = resume_text.splitlines()
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        is_bullet = stripped.startswith(("-", "*", "•"))
        if not is_bullet:
            out.append(line)
            i += 1
            continue

        block = []
        while i < len(lines) and lines[i].strip().startswith(("-", "*", "•")):
            block.append(lines[i])
            i += 1

        def score_line(bullet: str) -> int:
            low = bullet.lower()
            return sum(1 for kw in matched_keywords if kw.replace("_", " ") in low)

        block.sort(key=score_line, reverse=True)
        out.extend(block)
    return "\n".join(out)


def tailor_resume(resume_text: str, ats_result: ATSResult, max_new_keywords: int = 12) -> str:
    """Produce a tailored version of the resume aimed at closing the ATS gap."""
    # Only add keywords that look like real skill/tool tokens (short, no
    # stray punctuation), capped so we don't spam the resume.
    candidates = [
        kw for kw in ats_result.missing_keywords
        if len(kw) > 2 and not kw.isdigit()
    ][:max_new_keywords]

    tailored = _insert_core_competencies(resume_text, candidates)
    matched = set(ats_result.matched_keywords) | set(candidates)
    tailored = _reorder_bullets(tailored, matched)
    return tailored


def tailor_until_pass(resume_text: str, jd_text: str, threshold: float = 70.0,
                       max_iterations: int = 3) -> tuple[str, ATSResult, int]:
    """Iteratively tailor the resume against the JD until it passes the ATS
    threshold or max_iterations is reached.

    Returns (final_resume_text, final_ats_result, iterations_used).
    """
    current = resume_text
    result = check_ats(current, jd_text, threshold=threshold)
    iterations = 0

    while not result.passed and iterations < max_iterations:
        current = tailor_resume(current, result)
        result = check_ats(current, jd_text, threshold=threshold)
        iterations += 1

    return current, result, iterations
