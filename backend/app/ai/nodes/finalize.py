import time

from app.ai.nodes.llm_calls import add_usage, call_llm, log_node
from app.ai.prompts import summarize as prompt
from app.ai.providers.llm import LLMProvider
from app.ai.schemas import Summary
from app.ai.state import DocumentState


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
            "status": "completed",
            "final_report": {"summary": result.parsed.text},
        }
        log_node("finalize", state, started, **usage)
        return update

    return finalize
