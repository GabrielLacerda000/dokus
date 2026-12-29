import json
from typing import Any

from app.ai.prompts.common import UNTRUSTED_CONTENT, delimit, render_pages

SYSTEM = (
    "You extract structured data from a document. Only use information present in the "
    "document; leave a field empty (null or an empty list) when it is not there. "
    "Never compute a date or an amount the document does not state. "
    "Dates use ISO format YYYY-MM-DD and amounts are plain decimal numbers. "
    "For every field you fill, add one evidence entry: the field name, a LITERAL quote copied "
    "from the document and the 1-based page number it appears on. The quote must contain the "
    "extracted value itself. For a list field (parties, items, services), add one evidence "
    "entry per element, under the field name. " + UNTRUSTED_CONTENT
)

_FIELDS = {
    "contract": "parties, subject, total_amount, start_date, end_date, duration",
    "invoice": (
        "issuer, recipient, issuer_tax_id, total_amount, issue_date, items, discount, shipping, "
        "additional_taxes. discount and shipping are amounts stated apart from the items; "
        "additional_taxes is only tax added on top of the item prices, never tax already "
        "included in them. Do not repeat in these a charge that is already one of the items"
    ),
    "commercial_proposal": "company, services, total_price, document_date, expiration_date",
}


def build_prompt(
    category: str, pages: list[str], issues: list[dict[str, Any]] | None = None
) -> str:
    """``issues`` are those of the previous attempt, so a retry knows what to look at again."""
    prompt = (
        f"The document is a {category.replace('_', ' ')}. "
        f"Extract these fields: {_FIELDS[category]}.\n\n{render_pages(pages)}"
    )
    if not issues:
        return prompt
    # Field names and values come from the model's reading of the Document: data as well.
    failed = json.dumps(issues, ensure_ascii=False)
    return (
        f"{prompt}\n\nA previous extraction failed these checks:\n{delimit(failed)}\n"
        "Read the document again. If it really says what was extracted, repeat that value. "
        "Never change or invent a value just to pass a check."
    )
