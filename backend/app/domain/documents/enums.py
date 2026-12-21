from enum import StrEnum


class DocumentCategory(StrEnum):
    CONTRACT = "contract"
    INVOICE = "invoice"
    COMMERCIAL_PROPOSAL = "commercial_proposal"
    UNKNOWN = "unknown"


class ValidationRoute(StrEnum):
    """Next workflow node after validation; values match the graph node names."""

    RETRY_EXTRACTION = "retry_extraction"
    HUMAN_REVIEW = "human_review"
    FINALIZE = "finalize"


class WorkflowNode(StrEnum):
    """Names of the LangGraph nodes."""

    CLASSIFY_DOCUMENT = "classify_document"
    EXTRACT_INFORMATION = "extract_information"
    VALIDATE_EXTRACTION = "validate_extraction"
    RETRY_EXTRACTION = "retry_extraction"
    HUMAN_REVIEW = "human_review"
    APPLY_HUMAN_CORRECTIONS = "apply_human_corrections"
    FINALIZE = "finalize"
