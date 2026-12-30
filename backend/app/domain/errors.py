"""The codes of every refusal the API raises on purpose.

The front end keeps the same list and one message per code (``frontend/app/api/messages.ts``);
its tests fail if the two lists differ.
"""

from enum import StrEnum


class ErrorCode(StrEnum):
    UNSUPPORTED_FILE_TYPE = "unsupported_file_type"
    FILE_TOO_LARGE = "file_too_large"
    TEXT_TOO_LONG = "text_too_long"
    PDF_UNREADABLE = "pdf_unreadable"
    PDF_WITHOUT_TEXT = "pdf_without_text"
    EMPTY_TEXT = "empty_text"
    INVALID_CURSOR = "invalid_cursor"
    DOCUMENT_NOT_FOUND = "document_not_found"
    EXECUTION_NOT_FOUND = "execution_not_found"
    EXECUTION_IN_PROGRESS = "execution_in_progress"
    RESULT_NOT_READY = "result_not_ready"
    NOT_AWAITING_REVIEW = "not_awaiting_review"
    INVALID_CORRECTIONS = "invalid_corrections"
    USAGE_BUDGET_EXHAUSTED = "usage_budget_exhausted"
