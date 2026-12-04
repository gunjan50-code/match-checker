"""Get plain text out of an uploaded resume."""

import io
from pathlib import Path

from docx import Document
from docx.table import Table
from pypdf import PdfReader


def join_wrapped_lines(text: str) -> str:
    """A PDF stores a long bullet as several short lines. Join a line to the one above when it looks like
    a continuation: the line above is long and unfinished, and this one starts with a small letter."""
    joined: list[str] = []
    for line in (raw.strip() for raw in text.splitlines()):
        if joined and len(joined[-1]) >= 60 and joined[-1][-1] not in ".:;" and line[:1].islower():
            joined[-1] += " " + line
        else:
            joined.append(line)
    return "\n".join(joined)


def read_pdf(data: bytes) -> str:
    pages = PdfReader(io.BytesIO(data)).pages
    return join_wrapped_lines("\n".join(page.extract_text() for page in pages))


def read_docx(data: bytes) -> str:
    lines = []
    for block in Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                cells = dict.fromkeys(cell.text.strip() for cell in row.cells)  # merged cells repeat their text
                lines += [cell for cell in cells if cell]
        else:
            lines.append(block.text)
    return "\n".join(lines)


def read_text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")


READERS = {".pdf": read_pdf, ".docx": read_docx, ".txt": read_text}


def read_resume(filename: str, data: bytes) -> str:
    reader = READERS.get(Path(filename).suffix.lower())
    if reader is None:
        raise ValueError("Please upload a PDF, DOCX or TXT file.")
    try:
        text = reader(data).strip()
    except Exception as exc:
        raise ValueError("This file could not be read. Try pasting the text instead.") from exc
    if not text:
        raise ValueError("No text was found. A scanned PDF has to be pasted as text.")
    return text
