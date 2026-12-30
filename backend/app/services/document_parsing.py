import io
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from app.domain.errors import ErrorCode

PDF_MAGIC = b"%PDF-"


class InvalidDocumentError(Exception):
    """The uploaded file cannot be processed. ``status_code`` is the HTTP status to answer with."""

    def __init__(
        self,
        code: ErrorCode,
        message: str,
        status_code: int = 422,
        params: dict[str, int] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.params = params or {}
        self.status_code = status_code


@dataclass(frozen=True)
class ParsedDocument:
    mime_type: str
    extension: str
    pages: list[str]


def file_too_large(max_bytes: int) -> InvalidDocumentError:
    return InvalidDocumentError(
        ErrorCode.FILE_TOO_LARGE,
        f"File exceeds the maximum size of {max_bytes // (1024 * 1024)} MB",
        413,
        {"max_bytes": max_bytes},
    )


def text_too_long(characters: int, max_chars: int) -> InvalidDocumentError:
    return InvalidDocumentError(
        ErrorCode.TEXT_TOO_LONG,
        f"Document text exceeds the maximum of {max_chars} characters",
        413,
        {"characters": characters, "max_characters": max_chars},
    )


def parse_document(data: bytes, *, max_bytes: int, max_chars: int) -> ParsedDocument:
    """Validate an upload by its content and extract its text per page (TXT is one page).

    The whole text is sent to the LLM, so its length is capped as well as the file size.
    """
    if len(data) > max_bytes:
        raise file_too_large(max_bytes)
    parsed = _parse_pdf(data) if data.lstrip()[:5] == PDF_MAGIC else _parse_txt(data)
    characters = sum(len(page) for page in parsed.pages)
    if characters > max_chars:
        raise text_too_long(characters, max_chars)
    return parsed


def _parse_pdf(data: bytes) -> ParsedDocument:
    try:
        reader = PdfReader(io.BytesIO(data))
        pages = [(page.extract_text() or "").strip() for page in reader.pages]
    except (PyPdfError, ValueError, OSError, KeyError) as exc:
        raise InvalidDocumentError(ErrorCode.PDF_UNREADABLE, "The PDF could not be read") from exc
    if not any(pages):
        raise InvalidDocumentError(
            ErrorCode.PDF_WITHOUT_TEXT,
            "The PDF has no extractable text (scanned PDFs are not supported)",
        )
    return ParsedDocument(mime_type="application/pdf", extension="pdf", pages=pages)


def _parse_txt(data: bytes) -> ParsedDocument:
    unsupported = InvalidDocumentError(
        ErrorCode.UNSUPPORTED_FILE_TYPE, "Only PDF and plain text (TXT) files are supported"
    )
    if b"\x00" in data:
        raise unsupported
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise unsupported from exc
    if not text.strip():
        raise InvalidDocumentError(ErrorCode.EMPTY_TEXT, "The file has no text content")
    return ParsedDocument(mime_type="text/plain", extension="txt", pages=[text])
