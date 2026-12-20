"""Turn a meeting's documents into files the user keeps: Markdown, Word (DOCX) or PDF.

PDF is made by the window (WebView2 prints the page), so it lives in app.py.
Exported files are outside our data folder and are never deleted by the app.
"""

import re
from pathlib import Path

from moteinspelaren import meetings, templates

KINDS = {"sammanfattning": templates.SUMMARY, "anteckningar": templates.NOTES}
FORMATS = ("md", "docx", "pdf")
TIME = re.compile(r"\[\d\d:\d\d:\d\d\]")


class ExportError(Exception):
    """A problem the user can fix, with a message in Swedish."""


def document(folder: Path, kind: str) -> str:
    """The document as the app wrote it, notes with their transcript."""
    if kind not in KINDS:
        raise ExportError(f"Okänt dokument: {kind}")
    path = folder / KINDS[kind]
    if not path.exists():
        raise ExportError("Dokumentet finns inte. Det kan vara raderat efter 15 dagar.")
    return path.read_text("utf-8")


def file_name(folder: Path, kind: str, fmt: str) -> str:
    started = meetings.read_meta(folder)["startad"][:10]
    title = "Sammanfattning" if kind == "sammanfattning" else "Mötesanteckningar"
    return f"{title} {started}.{fmt}"


def markdown(text: str) -> str:
    """Our documents keep one statement per line; Markdown readers (and Notion)
    would join such lines into one paragraph, so they get a blank line between."""
    out: list[str] = []
    for line in text.splitlines():
        joined = out and out[-1] and not _block(out[-1]) and not _block(line)
        if joined and line.strip():
            out.append("")
        out.append(line)
    return "\n".join(out).strip() + "\n"


def _block(line: str) -> bool:
    return line.startswith(("- ", "|"))


def write_markdown(text: str, path: Path) -> None:
    path.write_text(markdown(text), "utf-8")


def write_docx(text: str, path: Path) -> None:
    """Headings, paragraphs, lists and tables, as in the app; time stamps in grey."""
    from docx import Document  # loads lxml; only needed when exporting
    from docx.shared import Pt, RGBColor

    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    grey = RGBColor(0x6B, 0x69, 0x63)
    rows: list[list[str]] = []

    def add_text(paragraph, line: str) -> None:
        for part in re.split(f"({TIME.pattern})", line):
            run = paragraph.add_run(part)
            if TIME.fullmatch(part):
                run.font.color.rgb, run.font.size = grey, Pt(9)

    def flush_table() -> None:
        if not rows:
            return
        table = doc.add_table(rows=0, cols=len(rows[0]))
        table.style = "Table Grid"
        for i, cells in enumerate(rows):
            row = table.add_row().cells
            for cell, value in zip(row, cells, strict=False):
                cell.text = value
                if i == 0:
                    cell.paragraphs[0].runs[0].bold = True
        rows.clear()

    for line in text.splitlines():
        if not line.startswith("|"):
            flush_table()
        if not line.strip() or line.strip() == "---":
            continue
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if not all(set(c) <= {"-", ":"} for c in cells):
                rows.append(cells)
        elif line.startswith("#"):
            level = len(line) - len(line.lstrip("#"))
            doc.add_heading(line.lstrip("#").strip(), level=min(level, 3))
        elif line.startswith("> "):
            doc.add_paragraph().add_run(line[2:]).italic = True
        elif line.startswith("- "):
            add_text(doc.add_paragraph(style="List Bullet"), line[2:])
        else:
            paragraph = doc.add_paragraph()
            if "____" in line:  # signature lines need room to sign
                paragraph.paragraph_format.space_before = Pt(36)
            add_text(paragraph, line)
    flush_table()
    doc.save(str(path))
