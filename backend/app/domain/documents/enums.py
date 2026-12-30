from enum import StrEnum


class DocumentCategory(StrEnum):
    CONTRACT = "contract"
    INVOICE = "invoice"
    COMMERCIAL_PROPOSAL = "commercial_proposal"
    UNKNOWN = "unknown"


class FieldKind(StrEnum):
    """What an extracted field holds, which decides how it is checked."""

    AMOUNT = "amount"
    DATE = "date"
    TAX_ID = "tax_id"
    NAME = "name"
    NAME_LIST = "name_list"
    ITEMS = "items"
    TEXT = "text"  # free text, not compared with its quote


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
