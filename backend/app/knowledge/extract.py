import io
from pathlib import PurePath

from docx import Document
from pypdf import PdfReader

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".docx"}


class UnsupportedFile(Exception):
    """The file type is not one of SUPPORTED_EXTENSIONS."""


class UnreadableFile(Exception):
    """The file is corrupt or contains no extractable text."""


def extract_text(filename: str, data: bytes) -> str:
    extension = PurePath(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFile(extension or "(no extension)")
    try:
        if extension == ".pdf":
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
        elif extension == ".docx":
            text = "\n".join(paragraph.text for paragraph in Document(io.BytesIO(data)).paragraphs)
        else:
            text = data.decode("utf-8", errors="replace")
    except Exception as exc:
        raise UnreadableFile(str(exc)) from exc
    text = text.strip()
    if not text:
        raise UnreadableFile("no extractable text")
    return text
