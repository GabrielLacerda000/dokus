from typing import Any

from langgraph.graph import END
from langgraph.types import interrupt

from app.ai.state import DocumentState
from app.domain.documents.corrections import apply_corrections
from app.domain.documents.enums import DocumentCategory, WorkflowNode
from app.domain.documents.schemas import Evidence
from app.domain.executions.schemas import Decision, ExecutionStatus


def human_review(state: DocumentState) -> dict:
    """Pause the workflow until a reviewer decides; resume with ``Command(resume=decision)``.

    The interrupt payload is what the review endpoint exposes; the resume value is the
    validated ``decision`` dict, stored as ``review_decision``. A reject ends the run.
    """
    decision = interrupt(
        {
            "document_type": state["document_type"],
            "extracted_data": state["extracted_data"],
            "issues": state["validation_errors"],
        }
    )
    update: dict[str, Any] = {"review_decision": decision}
    if decision["decision"] == Decision.REJECT:
        update["status"] = ExecutionStatus.REJECTED.value
    return update


def route_after_review(state: DocumentState) -> str:
    decision = state["review_decision"]
    if decision and decision["decision"] == Decision.APPROVE:
        return WorkflowNode.APPLY_HUMAN_CORRECTIONS
    return END


async def apply_human_corrections(state: DocumentState) -> dict:
    """Merge the reviewer's Corrections; they are final and never re-extracted by the model."""
    corrections = (state["review_decision"] or {}).get("corrections") or {}
    result = apply_corrections(
        DocumentCategory(state["document_type"]),
        state["extracted_data"] or {},
        [Evidence(**item) for item in state["evidence"]],
        state["document_pages"],
        corrections,
    )
    if corrections and result.corrected_fields == []:
        raise ValueError("corrections were not valid; the review endpoint validates them first")
    return {
        "extracted_data": result.data,
        "evidence": [item.model_dump() for item in result.evidence],
        "human_corrected_fields": result.corrected_fields,
        "validation_errors": [issue.model_dump(mode="json") for issue in result.issues],
    }
