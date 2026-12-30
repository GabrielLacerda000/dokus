import json
from collections.abc import Collection
from typing import Any

from app.ai.prompts.common import UNTRUSTED_CONTENT, delimit
from app.domain.documents.enums import DocumentCategory
from app.domain.documents.unverified import split_unverified

SYSTEM = (
    "You write a short summary (2-3 sentences) of a document from its already validated "
    "structured data. Do not invent facts that are not in the data. "
    "Unverified statements were copied from the document and not checked: report them only as "
    "what the document says, never as established fact or approval. "
    "Always write in Brazilian Portuguese, with amounts as R$ 1.234,56 "
    "and dates as dd/mm/aaaa. " + UNTRUSTED_CONTENT
)


def _block(data: dict[str, Any]) -> str:
    return delimit(json.dumps(data, ensure_ascii=False))


def build_prompt(
    category: str, data: dict[str, Any] | None, human_fields: Collection[str] = ()
) -> str:
    if data is None:
        return (
            f"The document was classified as '{category}'. No structured data applies. "
            "Write a one-sentence summary saying so."
        )
    validated, unverified = split_unverified(DocumentCategory(category), data, human_fields)
    prompt = f"Document category: {category}\nValidated data:\n{_block(validated)}"
    if unverified:
        prompt += (
            f"\nUnverified statements (what the document says, not checked):\n{_block(unverified)}"
        )
    return prompt
