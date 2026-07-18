"""Render a tailored resume (plain text with ALL-CAPS section headers) into
a styled, downloadable PDF using one of a few built-in templates.

Uses fpdf2, which is pure Python with no native/system dependencies — safer
to install than HTML-to-PDF tools like WeasyPrint, which need system
libraries (Cairo/Pango) that are a common source of install headaches.

Two templates are provided:
  - "classic": single-column, black-and-white, ATS-safe layout.
  - "sidebar": two-column layout with a colored sidebar for contact/skills.

Both are best-effort renders driven by a generic section parser, not a
pixel-perfect clone of any specific design — they're meant to produce a
clean, professional-looking resume from whatever tailored text the pipeline
produced.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from io import BytesIO

from fpdf import FPDF

TEMPLATES = ["classic", "sidebar"]
TEMPLATE_LABELS = {
    "classic": "Classic ATS (single column, black & white)",
    "sidebar": "Modern Sidebar (two column, colored)",
}

_CHAR_MAP = {
    "–": "-", "—": "-", "‘": "'", "’": "'",
    "“": '"', "”": '"', "•": "-", "…": "...",
}


def _sanitize(text: str) -> str:
    """Make text safe for fpdf2's core (latin-1-only) fonts."""
    for bad, good in _CHAR_MAP.items():
        text = text.replace(bad, good)
    text = unicodedata.normalize("NFKD", text)
    return text.encode("latin-1", "replace").decode("latin-1")


@dataclass
class ResumeSections:
    name: str
    contact: str
    sections: list[tuple[str, list[str]]] = field(default_factory=list)  # (header, body lines)


def parse_resume(text: str, fallback_name: str = "") -> ResumeSections:
    """Best-effort split of a plain-text resume into (header, body-lines)
    sections, using the common resume convention of ALL-CAPS section headers
    (SUMMARY, EXPERIENCE, EDUCATION, SKILLS, etc.) — the same convention
    resume_tailor.py's own output follows."""
    lines = [_sanitize(l) for l in text.splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)

    name = lines[0].strip() if lines else fallback_name
    contact = ""
    body_start = 1
    if len(lines) > 1 and lines[1].strip() and not _is_header(lines[1]):
        contact = lines[1].strip()
        body_start = 2

    sections: list[tuple[str, list[str]]] = []
    current_header: str | None = None
    current_lines: list[str] = []
    for line in lines[body_start:]:
        if _is_header(line):
            if current_header is not None or current_lines:
                sections.append((current_header or "", current_lines))
            current_header = line.strip()
            current_lines = []
        elif line.strip():
            current_lines.append(line)
    if current_header is not None or current_lines:
        sections.append((current_header or "", current_lines))

    return ResumeSections(name=name or fallback_name, contact=contact, sections=sections)


def _is_header(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 45 or s.startswith(("-", "*")):
        return False
    letters = [c for c in s if c.isalpha()]
    return bool(letters) and s == s.upper()


def _draw_bullet(pdf: FPDF, x: float, y: float, width: float, text: str, line_h: float = 6) -> None:
    pdf.set_fill_color(30, 30, 30)
    pdf.ellipse(x + 1, y + 2.6, 1.3, 1.3, "F")
    pdf.set_xy(x + 5, y)
    pdf.multi_cell(width - 5, line_h, text)


def render_classic(data: ResumeSections) -> bytes:
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    left, top, right = 18, 16, 18
    pdf.set_margins(left, top, right)
    page_w = 210 - left - right

    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 10, _sanitize(data.name.upper()), align="C", new_x="LMARGIN", new_y="NEXT")

    if data.contact:
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(90, 90, 90)
        pdf.cell(0, 7, _sanitize(data.contact), align="C", new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0, 0, 0)

    pdf.ln(2)

    for header, body_lines in data.sections:
        if header:
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(20, 20, 20)
            pdf.cell(0, 8, header, new_x="LMARGIN", new_y="NEXT")
            y = pdf.get_y()
            pdf.set_draw_color(20, 20, 20)
            pdf.line(left, y, 210 - right, y)
            pdf.ln(2)
            pdf.set_text_color(0, 0, 0)

        pdf.set_font("Helvetica", "", 10.5)
        for line in body_lines:
            stripped = line.strip()
            if not stripped:
                continue
            x, y = pdf.get_x(), pdf.get_y()
            if stripped.startswith(("-", "*")):
                _draw_bullet(pdf, left, y, page_w, stripped.lstrip("-* ").strip())
            else:
                pdf.set_xy(left, y)
                pdf.multi_cell(page_w, 6, stripped)
        pdf.ln(3)

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def render_sidebar(data: ResumeSections, accent_rgb: tuple[int, int, int] = (58, 110, 108)) -> bytes:
    pdf = FPDF(format="A4", unit="mm")
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()

    page_w, page_h = 210, 297
    sidebar_w = 68

    pdf.set_fill_color(*accent_rgb)
    pdf.rect(0, 0, sidebar_w, page_h, "F")

    sidebar_headers = {"SKILLS", "CORE COMPETENCIES", "CERTIFICATIONS", "LANGUAGES"}
    sidebar_sections = [s for s in data.sections if s[0].upper() in sidebar_headers]
    main_sections = [s for s in data.sections if s[0].upper() not in sidebar_headers]

    # --- sidebar ---
    sx, sy, sw = 8, 15, sidebar_w - 16
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(sx, sy)
    pdf.set_font("Helvetica", "B", 15)
    pdf.multi_cell(sw, 7, data.name)
    sy = pdf.get_y() + 2

    if data.contact:
        pdf.set_font("Helvetica", "", 9)
        for part in re.split(r"\s*\|\s*", data.contact):
            if not part.strip():
                continue
            pdf.set_xy(sx, sy)
            pdf.multi_cell(sw, 5.5, part.strip())
            sy = pdf.get_y()
        sy += 4

    for header, body_lines in sidebar_sections:
        pdf.set_xy(sx, sy)
        pdf.set_font("Helvetica", "B", 11)
        pdf.multi_cell(sw, 6, header)
        sy = pdf.get_y() + 1
        pdf.set_font("Helvetica", "", 9)
        for line in body_lines:
            text = line.strip().lstrip("-* ").strip()
            if not text:
                continue
            pdf.set_xy(sx, sy)
            pdf.multi_cell(sw, 5, "- " + text)
            sy = pdf.get_y()
        sy += 4
        if sy > page_h - 15:
            break

    # --- main content ---
    mx, my = sidebar_w + 10, 15
    mw = page_w - mx - 12
    pdf.set_text_color(20, 20, 20)

    for header, body_lines in main_sections:
        if header:
            pdf.set_xy(mx, my)
            pdf.set_font("Helvetica", "B", 12)
            pdf.set_text_color(*accent_rgb)
            pdf.multi_cell(mw, 7, header)
            pdf.set_text_color(20, 20, 20)
            my = pdf.get_y() + 1

        pdf.set_font("Helvetica", "", 10)
        for line in body_lines:
            stripped = line.strip()
            if not stripped:
                continue
            y = my
            if stripped.startswith(("-", "*")):
                _draw_bullet(pdf, mx, y, mw, stripped.lstrip("-* ").strip())
            else:
                pdf.set_xy(mx, y)
                pdf.multi_cell(mw, 6, stripped)
            my = pdf.get_y()
        my += 4
        if my > page_h - 15:
            break

    buf = BytesIO()
    pdf.output(buf)
    return buf.getvalue()


def render_resume_pdf(template: str, tailored_resume_text: str, candidate_name: str = "") -> bytes:
    """Parse tailored resume text and render it into the chosen template.
    Returns raw PDF bytes, ready to write to disk or hand to a download button."""
    if template not in TEMPLATES:
        raise ValueError(f"Unknown template '{template}'. Choose from: {TEMPLATES}")

    data = parse_resume(tailored_resume_text, fallback_name=candidate_name)
    if not data.name.strip() and candidate_name:
        data.name = candidate_name

    if template == "classic":
        return render_classic(data)
    return render_sidebar(data)