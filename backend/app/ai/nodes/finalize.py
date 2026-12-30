import logging
import time

from app.ai.nodes.llm_calls import add_usage, call_llm, log_node
from app.ai.prompts import summarize as prompt
from app.ai.providers.llm import (
    SHORT_MAX_OUTPUT_TOKENS,
    LLMProvider,
    LLMProviderError,
)
from app.ai.schemas import Summary
from app.ai.state import DocumentState
from app.domain.documents.enums import WorkflowNode
from app.domain.executions.schemas import ExecutionStatus

logger = logging.getLogger("app.workflow")

FALLBACK_SUMMARY = "Resumo indisponível: não foi possível consultar o modelo."


def make_finalize(provider: LLMProvider):
    async def finalize(state: DocumentState) -> dict:
        started = time.perf_counter()
        # The summary is cosmetic. If the provider fails, the run must still complete: by now
        # the data may hold a reviewer's Corrections, which a `failed` (terminal) run would lose.
        try:
            result = await call_llm(
                provider,
                prompt.build_prompt(
                    state["document_type"],
                    state["extracted_data"],
                    state["human_corrected_fields"],
                ),
                Summary,
                prompt.SYSTEM,
                SHORT_MAX_OUTPUT_TOKENS,
            )
            usage, summary = add_usage(state["usage"], result.usage), result.parsed.text
        except LLMProviderError as exc:
            usage, summary = add_usage(state["usage"], exc.usage), FALLBACK_SUMMARY
            logger.warning("summary unavailable, using fallback", extra={"node": "finalize"})
        update = {
            "usage": usage,
            "status": ExecutionStatus.COMPLETED.value,
            # finalize only writes the summary: it never touches extracted data, so human
            # Corrections applied earlier cannot be altered by model output.
            "final_report": {
                "summary": summary,
                "human_provided_fields": state["human_corrected_fields"],
            },
        }
        log_node(WorkflowNode.FINALIZE, state, started, **usage)
        return update

    return finalize
