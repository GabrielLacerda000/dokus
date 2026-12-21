from app.ai.prompts.common import render_pages

SYSTEM = (
    "You extract structured data from a document. Only use information present in the "
    "document; leave a field empty (null or an empty list) when it is not there. "
    "Dates use ISO format YYYY-MM-DD and amounts are plain decimal numbers. "
    "For every field you fill, add one evidence entry: the field name, a LITERAL quote copied "
    "from the document and the 1-based page number it appears on."
)

_FIELDS = {
    "contract": "parties, subject, total_amount, start_date, end_date, duration",
    "invoice": "issuer, recipient, issuer_tax_id, total_amount, issue_date, items",
    "commercial_proposal": "company, services, total_price, document_date, expiration_date",
}


def build_prompt(category: str, pages: list[str]) -> str:
    return (
        f"The document is a {category.replace('_', ' ')}. "
        f"Extract these fields: {_FIELDS[category]}.\n\n{render_pages(pages)}"
    )
