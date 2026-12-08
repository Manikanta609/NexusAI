import io
from pathlib import Path

from pypdf import PdfReader

SUPPORTED_TEXT_EXTENSIONS = {".txt", ".md", ".markdown"}
SUPPORTED_EXTENSIONS = SUPPORTED_TEXT_EXTENSIONS | {".pdf"}


class UnsupportedDocumentTypeError(ValueError):
    """Raised when an uploaded file has an unsupported extension or empty text."""


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract clean plain text from an uploaded TXT, Markdown, or PDF file."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise UnsupportedDocumentTypeError(
            f"Unsupported file type '{ext or 'unknown'}'. Supported types: {supported}"
        )

    if ext in SUPPORTED_TEXT_EXTENSIONS:
        text = content.decode("utf-8", errors="replace").strip()
    else:
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(page.strip() for page in pages if page.strip()).strip()

    if not text:
        raise UnsupportedDocumentTypeError(
            f"No readable text could be extracted from '{filename}'."
        )
    return text
