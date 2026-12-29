"""Data contracts for extracted Document data.

Dates are ISO strings (YYYY-MM-DD) and amounts are decimals. Dates stay as strings on
purpose: an LLM-produced "2024-13-45" must surface as an Issue during validation instead
of failing schema parsing.
"""

import re
from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator

# "1.234,56", "1234,5" or "15.000": comma for cents, dots every three digits.
_BRAZILIAN_AMOUNT = re.compile(r"-?(\d{1,3}(\.\d{3})+(,\d{1,2})?|\d+,\d{1,2})")


def _plain_amount(value: Any) -> Any:
    """Rewrite a Brazilian-formatted amount; anything else is left for Decimal to judge."""
    if not isinstance(value, str):
        return value
    text = "".join(value.replace("R$", "").split())
    if _BRAZILIAN_AMOUNT.fullmatch(text):
        return text.replace(".", "").replace(",", ".")
    return text


# The model and reviewers may write amounts as they appear in the Document.
Money = Annotated[Decimal, BeforeValidator(_plain_amount)]


def _top_level_field(value: Any) -> Any:
    """``items.0.amount`` or ``items[0]`` is a quote for ``items``."""
    return re.split(r"[.\[]", value)[0] if isinstance(value, str) else value


class Evidence(BaseModel):
    """Literal quote from the Document backing one extracted field."""

    # The model sometimes cites one entry of a list field.
    field: Annotated[str, BeforeValidator(_top_level_field)]
    quote: str
    page: int  # 1-based


class Issue(BaseModel):
    """A field that failed deterministic validation."""

    field: str
    reason: str
    extracted_value: Any = None


class LineItem(BaseModel):
    description: str | None = None
    amount: Money | None = None


class ContractData(BaseModel):
    parties: list[str] = []
    subject: str | None = None
    total_amount: Money | None = None
    start_date: str | None = None
    end_date: str | None = None
    duration: str | None = None


class InvoiceData(BaseModel):
    issuer: str | None = None
    recipient: str | None = None
    issuer_tax_id: str | None = None
    total_amount: Money | None = None
    issue_date: str | None = None
    items: list[LineItem] = []
    # What separates the total from the sum of the items.
    discount: Money | None = None
    shipping: Money | None = None
    additional_taxes: Money | None = None  # charged on top, not already in the item prices


class CommercialProposalData(BaseModel):
    company: str | None = None
    services: list[LineItem] = []
    total_price: Money | None = None
    document_date: str | None = None
    expiration_date: str | None = None
