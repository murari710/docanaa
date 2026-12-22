"""Answer export utilities for generating formatted TXT and PDF downloads."""

from datetime import datetime, timezone
from typing import Any, Sequence

from fpdf import FPDF


class ExportError(Exception):
    """Raised when an answer cannot be exported."""


_UNICODE_REPLACEMENTS = {
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "--",
    "\u2022": "-",
    "\u2026": "...",
    "\u00a0": " ",
}


def _to_pdf_safe_text(text: str) -> str:
    """Convert common Unicode punctuation to Latin-1-safe equivalents for built-in PDF fonts."""
    normalized = text
    for src, target in _UNICODE_REPLACEMENTS.items():
        normalized = normalized.replace(src, target)
    return normalized.encode("latin-1", errors="replace").decode("latin-1")


def _validate_export_inputs(question: str, answer: str) -> tuple[str, str]:
    """Validate that exported question and answer are non-empty."""
    clean_answer = (answer or "").strip()
    if not clean_answer:
        raise ExportError("Cannot export an empty answer.")
    clean_question = (question or "").strip() or "Document Question"
    return clean_question, clean_answer


def _format_sources_lines(sources: Sequence[dict[str, Any]] | None) -> list[str]:
    """Format public source citations without exposing internal IDs or credentials."""
    if not sources:
        return ["No source citations attached."]

    lines: list[str] = []
    for idx, src in enumerate(sources, start=1):
        filename = str(src.get("filename", "Unknown document")).strip()
        page_number = src.get("page_number")
        location = str(src.get("location", "")).strip()
        if page_number is not None:
            loc_display = f"Page {page_number}"
        elif location:
            loc_display = location
        else:
            loc_display = "Document"

        line = f"{idx}. {filename} ({loc_display})"
        excerpt = str(src.get("excerpt", "")).strip()
        if excerpt:
            line += f"\n   Excerpt: \"{excerpt}\""
        lines.append(line)
    return lines


def export_answer_to_txt(
    question: str,
    answer: str,
    sources: Sequence[dict[str, Any]] | None = None,
    exported_at: datetime | None = None,
) -> bytes:
    """Render a professionally formatted UTF-8 TXT document for an answer."""
    clean_question, clean_answer = _validate_export_inputs(question, answer)
    timestamp = (exported_at or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M:%S UTC")
    source_lines = _format_sources_lines(sources)

    parts = [
        "AI-POWERED DOCUMENT INTELLIGENCE ASSISTANT",
        "Answer Export",
        "=" * 60,
        f"Exported At : {timestamp}",
        "",
        "QUESTION",
        "-" * 60,
        clean_question,
        "",
        "ANSWER",
        "-" * 60,
        clean_answer,
        "",
        "SOURCE REFERENCES",
        "-" * 60,
        *source_lines,
        "",
    ]
    return "\n".join(parts).encode("utf-8")


def export_answer_to_pdf(
    question: str,
    answer: str,
    sources: Sequence[dict[str, Any]] | None = None,
    exported_at: datetime | None = None,
) -> bytes:
    """Render a cleanly formatted PDF document for an answer and return raw PDF bytes."""
    clean_question, clean_answer = _validate_export_inputs(question, answer)
    timestamp = (exported_at or datetime.now(timezone.utc)).strftime("%Y-%m-%d %H:%M:%S UTC")
    source_lines = _format_sources_lines(sources)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # Header
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 10, "AI-Powered Document Intelligence Assistant", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(0, 6, f"Answer Export  |  {timestamp}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # Question section
    pdf.set_text_color(0, 0, 0)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Question", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, _to_pdf_safe_text(clean_question))
    pdf.ln(4)

    # Answer section
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Answer", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.multi_cell(0, 6, _to_pdf_safe_text(clean_answer))
    pdf.ln(4)

    # Sources section
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, "Source References", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    for line in source_lines:
        pdf.multi_cell(0, 5.5, _to_pdf_safe_text(line))
        pdf.ln(1.5)

    output = pdf.output()
    return bytes(output)
