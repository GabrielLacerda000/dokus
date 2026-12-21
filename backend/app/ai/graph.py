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
from app.domain.documents.enums import DocumentCategory, WorkflowNode
from app.domain.documents.schemas import Issue
from app.domain.executions.schemas import ExecutionStatus, route_after_validation


def route_after_classification(state: DocumentState) -> str:
    if state["document_type"] == DocumentCategory.UNKNOWN:
        return WorkflowNode.FINALIZE
    return WorkflowNode.EXTRACT_INFORMATION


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
        "status": ExecutionStatus.RUNNING.value,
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
    graph.add_node(WorkflowNode.CLASSIFY_DOCUMENT, make_classify_document(provider))
    graph.add_node(WorkflowNode.EXTRACT_INFORMATION, make_extract_information(provider))
    graph.add_node(WorkflowNode.VALIDATE_EXTRACTION, validate_extraction_node)
    graph.add_node(WorkflowNode.RETRY_EXTRACTION, make_retry_extraction(provider))
    graph.add_node(WorkflowNode.HUMAN_REVIEW, human_review)
    graph.add_node(WorkflowNode.APPLY_HUMAN_CORRECTIONS, apply_human_corrections)
    graph.add_node(WorkflowNode.FINALIZE, make_finalize(provider))

    graph.add_edge(START, WorkflowNode.CLASSIFY_DOCUMENT)
    graph.add_conditional_edges(
        WorkflowNode.CLASSIFY_DOCUMENT,
        route_after_classification,
        [WorkflowNode.EXTRACT_INFORMATION, WorkflowNode.FINALIZE],
    )
    graph.add_edge(WorkflowNode.EXTRACT_INFORMATION, WorkflowNode.VALIDATE_EXTRACTION)
    graph.add_edge(WorkflowNode.RETRY_EXTRACTION, WorkflowNode.VALIDATE_EXTRACTION)
    graph.add_conditional_edges(
        WorkflowNode.VALIDATE_EXTRACTION,
        route_after_validation_node,
        [WorkflowNode.FINALIZE, WorkflowNode.RETRY_EXTRACTION, WorkflowNode.HUMAN_REVIEW],
    )
    graph.add_conditional_edges(
        WorkflowNode.HUMAN_REVIEW, route_after_review, [WorkflowNode.APPLY_HUMAN_CORRECTIONS, END]
    )
    graph.add_edge(WorkflowNode.APPLY_HUMAN_CORRECTIONS, WorkflowNode.FINALIZE)
    graph.add_edge(WorkflowNode.FINALIZE, END)
    return graph.compile(checkpointer=checkpointer)


async def load_state(checkpointer: Any, thread_id: str) -> DocumentState:
    """Read the checkpointed state of a (paused) run; no node runs, so no provider is needed."""
    graph = build_graph(cast(LLMProvider, None), checkpointer)
    snapshot = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    return cast(DocumentState, snapshot.values)


async def is_paused_for_review(checkpointer: Any, thread_id: str) -> bool:
    """True if the run is still parked at ``human_review``, so a Decision can resume it."""
    graph = build_graph(cast(LLMProvider, None), checkpointer)
    snapshot = await graph.aget_state({"configurable": {"thread_id": thread_id}})
    return tuple(snapshot.next) == (WorkflowNode.HUMAN_REVIEW,)
