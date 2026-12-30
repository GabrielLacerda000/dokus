import time

from pydantic import BaseModel

from app.ai.nodes.llm_calls import add_usage, call_llm, log_node
from app.ai.prompts import extract as prompt
from app.ai.providers.llm import LLMProvider
from app.ai.schemas import (
    CommercialProposalExtraction,
    ContractExtraction,
    InvoiceExtraction,
)
from app.ai.state import DocumentState
from app.domain.documents.enums import WorkflowNode

_SCHEMAS: dict[str, type[BaseModel]] = {
    "contract": ContractExtraction,
    "invoice": InvoiceExtraction,
    "commercial_proposal": CommercialProposalExtraction,
}


def make_extract_information(provider: LLMProvider):
    async def extract_information(state: DocumentState) -> dict:
        started = time.perf_counter()
        category = state["document_type"]
        result = await call_llm(
            provider,
            # Empty on the first attempt; on the retry, what the first one failed.
            prompt.build_prompt(category, state["document_pages"], state["validation_errors"]),
            _SCHEMAS[category],
            prompt.SYSTEM,
        )
        extraction = result.parsed
        update = {
            "extracted_data": extraction.data.model_dump(mode="json"),
            "evidence": [item.model_dump() for item in extraction.evidence],
            "usage": add_usage(state["usage"], result.usage),
        }
        log_node(WorkflowNode.EXTRACT_INFORMATION, state, started, **update["usage"])
        return update

    return extract_information


def make_retry_extraction(provider: LLMProvider):
    """The single allowed second extraction attempt; routing caps retries at MAX_RETRIES."""
    extract_information = make_extract_information(provider)

    async def retry_extraction(state: DocumentState) -> dict:
        update = await extract_information(state)
        return {**update, "retry_count": state["retry_count"] + 1}

    return retry_extraction
