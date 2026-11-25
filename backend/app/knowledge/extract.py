import io
from pathlib import PurePath

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}


class UnsupportedFile(Exception):
    """The file type is not one of SUPPORTED_EXTENSIONS."""


class UnreadableFile(Exception):
    """The file is corrupt or contains no extractable text."""


def _docx_text(document) -> str:
    """Paragraphs and tables in document order. Size guides are usually tables, so reading
    only `document.paragraphs` would silently drop exactly the content Visitors ask about."""
    blocks = []
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            blocks.append(Paragraph(child, document).text)
        elif child.tag == qn("w:tbl"):
            for row in Table(child, document).rows:
                cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                # A merged cell repeats in every column it spans: keep it once.
                unique = [c for i, c in enumerate(cells) if c and c not in cells[:i]]
                blocks.append(" | ".join(unique))
    return "\n".join(blocks)


def _decode_text(data: bytes) -> str:
    """UTF-8 (with or without BOM), UTF-16 with a BOM, or Windows-1252 (what Notepad saves
    as 'ANSI'). Anything else is rejected rather than stored as garbled text."""
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252")
    except UnicodeDecodeError as exc:
        raise UnreadableFile("unknown text encoding") from exc


def extract_text(filename: str, data: bytes) -> str:
    extension = PurePath(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFile(extension or "(no extension)")
    try:
        if extension == ".pdf":
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        elif extension == ".docx":
            text = _docx_text(Document(io.BytesIO(data)))
        else:
            text = _decode_text(data)
    except UnreadableFile:
        raise
    except Exception as exc:
        raise UnreadableFile(str(exc)) from exc
    text = text.strip()
    if not text:
        raise UnreadableFile("no extractable text")
    return text
