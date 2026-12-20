from dataclasses import dataclass


class InvalidDocumentError(Exception):
    """The uploaded file cannot be processed. ``status_code`` is the HTTP status to answer with."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class ParsedDocument:
    mime_type: str
    extension: str
    pages: list[str]
