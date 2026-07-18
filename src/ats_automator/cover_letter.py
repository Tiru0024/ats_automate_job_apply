"""Template-based cover letter generation.

Pulls the top matched keywords (things the resume genuinely demonstrates) and
weaves them into a short, standard three-paragraph cover letter. No LLM /
external API call — fully deterministic and offline, matching the rest of
this project.
"""
from __future__ import annotations

from datetime import date

from .ats_checker import ATSResult

TEMPLATE = """{date}

Dear {company} Hiring Team,

I'm writing to apply for the {role} position at {company}. Based on the job \
description, this role calls for {keyword_phrase}, and that lines up closely \
with my background: {highlight_sentence}

{body_paragraph}

I'd welcome the chance to talk about how I can contribute to your team. Thank \
you for your time and consideration.

Sincerely,
{candidate_name}
"""


def _keyword_phrase(ats_result: ATSResult, exclude: set[str], limit: int = 5) -> str:
    """Pick the top JD keywords by importance (frequency weight), regardless
    of whether the resume currently matches them, for the opening line.
    `exclude` keeps this from repeating whatever the highlight sentence used."""
    ranked = sorted(
        ats_result.jd_keyword_weights.items(), key=lambda kv: kv[1], reverse=True
    )
    filtered = [k for k, _ in ranked if k not in exclude]
    display = [k.replace("_", " ") for k in filtered[:limit]]
    if not display:
        return "a strong fit for this role"
    if len(display) == 1:
        return display[0]
    return ", ".join(display[:-1]) + f", and {display[-1]}"


def _highlight_sentence(matched_keywords: list[str], limit: int = 4) -> str:
    display = [k.replace("_", " ") for k in matched_keywords[:limit]]
    if not display:
        return "I bring relevant hands-on experience I'm eager to put to work here."
    joined = ", ".join(display[:-1]) + (f", and {display[-1]}" if len(display) > 1 else display[0])
    return f"I've worked hands-on with {joined}, and I bring that experience directly to this role."


def generate_cover_letter(candidate_name: str, company: str, role: str,
                           ats_result: ATSResult,
                           body_paragraph: str | None = None) -> str:
    """Generate a cover letter string from ATS match data."""
    highlight_sentence = _highlight_sentence(ats_result.matched_keywords)
    keyword_phrase = _keyword_phrase(ats_result, exclude=set(ats_result.matched_keywords[:4]))

    if body_paragraph is None:
        body_paragraph = (
            f"In my previous roles I've focused on delivering measurable results "
            f"while continuously building skills that map directly onto what "
            f"{company} is looking for in this {role} position. I'm confident I "
            f"can ramp up quickly and start contributing from day one."
        )

    return TEMPLATE.format(
        date=date.today().strftime("%B %d, %Y"),
        company=company,
        role=role,
        keyword_phrase=keyword_phrase,
        highlight_sentence=highlight_sentence,
        body_paragraph=body_paragraph,
        candidate_name=candidate_name,
    )
