import time

from app.ai.nodes.llm_calls import add_usage, call_llm, log_node
from app.ai.prompts import summarize as prompt
from app.ai.providers.llm import LLMProvider
from app.ai.schemas import Summary
from app.ai.state import DocumentState
from app.domain.documents.enums import WorkflowNode
from app.domain.executions.schemas import ExecutionStatus


def make_finalize(provider: LLMProvider):
    async def finalize(state: DocumentState) -> dict:
        started = time.perf_counter()
        result = await call_llm(
            provider,
            prompt.build_prompt(state["document_type"], state["extracted_data"]),
            Summary,
            prompt.SYSTEM,
        )
        usage = add_usage(state, result)
        update = {
            "usage": usage,
            "status": ExecutionStatus.COMPLETED.value,
            # finalize only writes the summary: it never touches extracted data, so human
            # Corrections applied earlier cannot be altered by model output.
            "final_report": {
                "summary": result.parsed.text,
                "human_provided_fields": state["human_corrected_fields"],
            },
        }
        log_node(WorkflowNode.FINALIZE, state, started, **usage)
        return update

    return finalize
