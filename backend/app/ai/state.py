from typing import Any, TypedDict


class DocumentState(TypedDict):
    document_id: str
    document_pages: list[str]  # text per page; a TXT file is a single page
    document_type: str | None

    extracted_data: dict[str, Any] | None
    validation_errors: list[dict[str, Any]]  # serialised Issues
    evidence: list[dict[str, Any]]

    requires_review: bool
    review_decision: dict[str, Any] | None
    human_corrected_fields: list[str]  # fields whose value a reviewer supplied

    retry_count: int
    status: str  # an ExecutionStatus value: running, completed or rejected
    final_report: dict[str, Any] | None

    usage: dict[str, int]  # accumulated input_tokens / output_tokens
