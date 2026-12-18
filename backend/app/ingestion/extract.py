import io
import re
from dataclasses import dataclass

from pypdf import PdfReader

from app.core.config import Settings


class IngestionError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Page:
    number: int
    text: str


@dataclass(frozen=True)
class Chunk:
    ordinal: int
    page: int
    start: int
    end: int
    text: str


def identify_file(name: str, content: bytes) -> str:
    if not content:
        raise IngestionError("empty_file")
    if name.lower().endswith(".pdf") and content.startswith(b"%PDF-"):
        return "application/pdf"
    if name.lower().endswith(".txt"):
        try:
            decoded = content.decode("utf-8-sig")
        except UnicodeError:
            raise IngestionError("invalid_utf8") from None
        if "\x00" in decoded or any(ord(c) < 32 and c not in "\t\n\r\f" for c in decoded):
            raise IngestionError("invalid_text")
        return "text/plain"
    raise IngestionError("unsupported_file")


def extract_pages(content: bytes, mime: str, settings: Settings) -> list[Page]:
    if mime == "text/plain":
        pages = [
            Page(i + 1, text) for i, text in enumerate(content.decode("utf-8-sig").split("\f"))
        ]
    else:
        try:
            reader = PdfReader(io.BytesIO(content), strict=False)
            if reader.is_encrypted:
                raise IngestionError("encrypted_pdf")
            if len(reader.pages) > settings.max_pdf_pages:
                raise IngestionError("too_many_pages")
            pages = []
            total = 0
            for index, page in enumerate(reader.pages, 1):
                text = (page.extract_text() or "").replace("\x00", "")
                total += len(text)
                if total > settings.max_document_chars:
                    raise IngestionError("text_limit")
                pages.append(Page(index, text))
        except IngestionError:
            raise
        except Exception:
            raise IngestionError("invalid_pdf") from None
    if len(pages) > settings.max_pdf_pages:
        raise IngestionError("too_many_pages")
    if sum(len(p.text) for p in pages) > settings.max_document_chars:
        raise IngestionError("text_limit")
    if not any(p.text.strip() for p in pages):
        raise IngestionError("no_extractable_text")
    return pages


def chunk_pages(pages: list[Page], size: int, overlap: int) -> list[Chunk]:
    if size < 1 or not 0 <= overlap < size:
        raise ValueError("invalid chunk configuration")
    output = []
    # Explicit word/punctuation units, not model tokens; offsets are Python Unicode code points.
    for page in pages:
        matches = list(re.finditer(r"\w+|[^\w\s]", page.text))
        for i in range(0, len(matches), size - overlap):
            last = min(i + size, len(matches))
            start, end = matches[i].start(), matches[last - 1].end()
            output.append(Chunk(len(output), page.number, start, end, page.text[start:end]))
            if last == len(matches):
                break
    return output
