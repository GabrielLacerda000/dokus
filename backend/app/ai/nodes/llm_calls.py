import asyncio
import logging
from typing import Any

from pydantic import BaseModel

from app.ai.providers.llm import MAX_OUTPUT_TOKENS, LLMProvider, LLMResult, TokenUsage
from app.ai.state import DocumentState
from app.core.timing import elapsed_ms
from app.domain.executions.schemas import ExecutionStatus

logger = logging.getLogger("app.workflow")


async def call_llm[T: BaseModel](
    provider: LLMProvider,
    prompt: str,
    schema: type[T],
    system: str,
    max_output_tokens: int = MAX_OUTPUT_TOKENS,
) -> LLMResult[T]:
    """The provider is synchronous; run it off the event loop."""
    return await asyncio.to_thread(
        provider.generate_structured,
        prompt,
        schema,
        system=system,
        max_output_tokens=max_output_tokens,
    )


def add_usage(usage: dict[str, int], spent: TokenUsage | None) -> dict[str, int]:
    """``usage`` plus what one response spent; ``None`` when no response was received."""
    spent = spent or TokenUsage()
    return {
        "input_tokens": usage.get("input_tokens", 0) + spent.input_tokens,
        "output_tokens": usage.get("output_tokens", 0) + spent.output_tokens,
    }


def log_node(node: str, state: DocumentState, started: float, **extra: Any) -> None:
    """Identifiers, counts and timings only: never document content (PRD 11.4)."""
    logger.info(
        "workflow node finished",
        extra={
            "node": node,
            "status": ExecutionStatus.RUNNING,
            "document_id": state["document_id"],
            "retry_count": state["retry_count"],
            "duration_ms": elapsed_ms(started),
            **extra,
        },
    )
