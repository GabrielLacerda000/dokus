import time

from app.ai.nodes.llm_calls import log_node
from app.ai.state import DocumentState
from app.domain.documents.enums import DocumentCategory, WorkflowNode
from app.domain.documents.schemas import Evidence
from app.domain.documents.validators import validate_extraction


async def validate_extraction_node(state: DocumentState) -> dict:
    started = time.perf_counter()
    issues = validate_extraction(
        DocumentCategory(state["document_type"]),
        state["extracted_data"] or {},
        [Evidence(**item) for item in state["evidence"]],
        state["document_pages"],
    )
    update = {"validation_errors": [issue.model_dump(mode="json") for issue in issues]}
    log_node(WorkflowNode.VALIDATE_EXTRACTION, state, started, issue_count=len(issues))
    return update
