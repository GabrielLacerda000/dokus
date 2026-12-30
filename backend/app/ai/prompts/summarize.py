import json
from typing import Any

from app.ai.prompts.common import UNTRUSTED_CONTENT, delimit

SYSTEM = (
    "You write a short summary (2-3 sentences) of a document from its already validated "
    "structured data. Do not invent facts that are not in the data. "
    "Always write in Brazilian Portuguese, with amounts as R$ 1.234,56 "
    "and dates as dd/mm/aaaa. " + UNTRUSTED_CONTENT
)


def build_prompt(category: str, data: dict[str, Any] | None) -> str:
    if data is None:
        return (
            f"The document was classified as '{category}'. No structured data applies. "
            "Write a one-sentence summary saying so."
        )
    validated = delimit(json.dumps(data, ensure_ascii=False))
    return f"Document category: {category}\nValidated data:\n{validated}"
