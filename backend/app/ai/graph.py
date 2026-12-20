from typing import Any, cast

from langgraph.graph import END, START, StateGraph

from app.ai.nodes.classify import make_classify_document
from app.ai.nodes.extract import make_extract_information, make_retry_extraction
from app.ai.nodes.finalize import make_finalize
from app.ai.nodes.human_review import (
    apply_human_corrections,
    human_review,
    route_after_review,
)
from app.ai.nodes.validate import validate_extraction_node
from app.ai.providers.llm import LLMProvider
from app.ai.state import DocumentState
from app.domain.documents.enums import DocumentCategory
from app.domain.documents.schemas import Issue
from app.domain.executions.schemas import route_after_validation


def route_after_classification(state: DocumentState) -> str:
    if state["document_type"] == DocumentCategory.UNKNOWN:
        return "finalize"
    return "extract_information"


def route_after_validation_node(state: DocumentState) -> str:
    route = route_after_validation(
        retry_count=state["retry_count"],
        issues=[Issue(**item) for item in state["validation_errors"]],
    )
    return route.value  # ValidationRoute values are the node names


def initial_state(document_id: str, pages: list[str]) -> DocumentState:
    return {
        "document_id": document_id,
        "document_pages": pages,
        "document_type": None,
        "extracted_data": None,
        "validation_errors": [],
        "evidence": [],
        "requires_review": False,
        "review_decision": None,
        "human_corrected_fields": [],
        "retry_count": 0,
        "status": "running",
        "final_report": None,
        "usage": {"input_tokens": 0, "output_tokens": 0},
    }


def build_graph(provider: LLMProvider, checkpointer: Any | None = None):
    """classify -> extract -> validate -> (finalize | retry once | human_review).

    ``human_review`` -> approve: apply_human_corrections -> finalize; reject: END (rejected).

    Unknown documents skip extraction. ``human_review`` pauses via ``interrupt()`` and needs a
    checkpointer to be resumable.
    """
    graph = StateGraph(DocumentState)
    graph.add_node("classify_document", make_classify_document(provider))
    graph.add_node("extract_information", make_extract_information(provider))
    graph.add_node("validate_extraction", validate_extraction_node)
    graph.add_node("retry_extraction", make_retry_extraction(provider))
    graph.add_node("human_review", human_review)
    graph.add_node("apply_human_corrections", apply_human_corrections)
    graph.add_node("finalize", make_finalize(provider))

    graph.add_edge(START, "classify_document")
    graph.add_conditional_edges(
        "classify_document",
        route_after_classification,
        ["extract_information", "finalize"],
    )
    graph.add_edge("extract_information", "validate_extraction")
    graph.add_edge("retry_extraction", "validate_extraction")
    graph.add_conditional_edges(
        "validate_extraction",
        route_after_validation_node,
        ["finalize", "retry_extraction", "human_review"],
    )
    graph.add_conditional_edges(
        "human_review", route_after_review, ["apply_human_corrections", END]
    )
    graph.add_edge("apply_human_corrections", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=checkpointer)


async def load_state(checkpointer: Any, thread_id: str) -> DocumentState:
    """Read the checkpointed state of a (paused) run; no node runs, so no provider is needed."""
    graph = build_graph(cast(LLMProvider, None), checkpointer)
    snapshot = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    return cast(DocumentState, snapshot.values)
