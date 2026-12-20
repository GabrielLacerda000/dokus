from langgraph.types import interrupt

from app.ai.state import DocumentState


def human_review(state: DocumentState) -> dict:
    """Pause the workflow until a reviewer decides; resume with ``Command(resume=decision)``.

    The interrupt payload is what the review endpoint exposes; the resume value is the
    validated ``decision`` dict, stored as ``review_decision``.
    """
    decision = interrupt(
        {
            "document_type": state["document_type"],
            "extracted_data": state["extracted_data"],
            "issues": state["validation_errors"],
        }
    )
    return {"review_decision": decision}
