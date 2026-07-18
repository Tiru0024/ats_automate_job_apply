"""Load resume / job description text from .txt, .docx, or .pdf files.

Both the CLI and the GUI funnel through `load_text()` so file-format support
stays in exactly one place.
"""
from __future__ import annotations

from pathlib import Path

SUPPORTED_EXTENSIONS = {".txt", ".pdf", ".docx"}


def load_text(path: str | Path) -> str:
    """Read a resume/job-description file and return its plain text content.

    Supports .txt (read directly), .docx (via python-docx, including text
    inside tables), and .pdf (via pypdf, text-layer extraction only — scanned
    image-only PDFs will raise a clear error rather than silently returning
    nothing).
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"File not found: {path}")

    suffix = p.suffix.lower()
    if suffix == ".txt":
        return p.read_text(encoding="utf-8", errors="replace")
    if suffix == ".pdf":
        return _load_pdf(p)
    if suffix == ".docx":
        return _load_docx(p)

    raise ValueError(
        f"Unsupported file type '{suffix or '(none)'}'. "
        f"Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}"
    )


def _load_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ImportError(
            "Reading .pdf files requires the 'pypdf' package. "
            "Install it with: pip install pypdf"
        ) from exc

    reader = PdfReader(str(path))
    pages_text = [page.extract_text() or "" for page in reader.pages]
    text = "\n".join(pages_text).strip()

    if not text:
        raise ValueError(
            f"No extractable text found in '{path.name}'. It may be a "
            f"scanned/image-only PDF — try exporting it as .txt or .docx instead."
        )
    return text


def _load_docx(path: Path) -> str:
    try:
        import docx  # python-docx
    except ImportError as exc:
        raise ImportError(
            "Reading .docx files requires the 'python-docx' package. "
            "Install it with: pip install python-docx"
        ) from exc

    document = docx.Document(str(path))
    lines = [p.text for p in document.paragraphs]

    # Resumes sometimes use tables for layout (e.g. skills grids) — pull that
    # text out too so it isn't silently dropped.
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                lines.append(cell.text)

    text = "\n".join(line for line in lines if line.strip())
    if not text.strip():
        raise ValueError(f"No text found in '{path.name}'.")
    return text