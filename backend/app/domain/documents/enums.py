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
