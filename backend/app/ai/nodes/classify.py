import time

from app.ai.nodes.llm_calls import add_usage, call_llm, log_node
from app.ai.prompts import classify as prompt
from app.ai.providers.llm import SHORT_MAX_OUTPUT_TOKENS, LLMProvider
from app.ai.schemas import Classification
from app.ai.state import DocumentState
from app.domain.documents.enums import WorkflowNode


def make_classify_document(provider: LLMProvider):
    async def classify_document(state: DocumentState) -> dict:
        started = time.perf_counter()
        result = await call_llm(
            provider,
            prompt.build_prompt(state["document_pages"]),
            Classification,
            prompt.SYSTEM,
            SHORT_MAX_OUTPUT_TOKENS,
        )
        update = {
            "document_type": result.parsed.category,
            "usage": add_usage(state["usage"], result.usage),
        }
        log_node(WorkflowNode.CLASSIFY_DOCUMENT, state, started, **update["usage"])
        return update

    return classify_document
