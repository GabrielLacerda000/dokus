"""Data contracts for extracted Document data.

Dates are ISO strings (YYYY-MM-DD) and amounts are decimals. Dates stay as strings on
purpose: an LLM-produced "2024-13-45" must surface as an Issue during validation instead
of failing schema parsing.
"""

import re
from decimal import Decimal
from typing import Annotated, Any, NamedTuple

from pydantic import BaseModel, BeforeValidator

from app.domain.documents.enums import DocumentCategory, FieldKind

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


class Adjustment(NamedTuple):
    sign: int  # how it enters the total
    words: frozenset[str]  # the words that let a line of the Document name an amount as it


# The Adjustments of an invoice, by field. "taxa" is left out on purpose: an omitted "Taxa de
# instalação" item could otherwise close the total.
ADJUSTMENTS = {
    "discount": Adjustment(-1, frozenset({"desconto", "descontos", "abatimento", "abatimentos"})),
    "shipping": Adjustment(
        1, frozenset({"frete", "fretes", "entrega", "entregas", "transporte", "transportes"})
    ),
    "additional_taxes": Adjustment(
        1, frozenset({"imposto", "impostos", "tributo", "tributos", "ipi", "ipis", "icms", "iss"})
    ),
}


# Every field of a category schema declares its FieldKind; the validators, the quote check
# and the extraction prompt are derived from these declarations.


class ContractData(BaseModel):
    parties: Annotated[list[str], FieldKind.NAME_LIST] = []
    subject: Annotated[str | None, FieldKind.TEXT] = None
    total_amount: Annotated[Money | None, FieldKind.AMOUNT] = None
    start_date: Annotated[str | None, FieldKind.DATE] = None
    end_date: Annotated[str | None, FieldKind.DATE] = None
    duration: Annotated[str | None, FieldKind.TEXT] = None


class InvoiceData(BaseModel):
    issuer: Annotated[str | None, FieldKind.NAME] = None
    recipient: Annotated[str | None, FieldKind.NAME] = None
    issuer_tax_id: Annotated[str | None, FieldKind.TAX_ID] = None
    total_amount: Annotated[Money | None, FieldKind.AMOUNT] = None
    issue_date: Annotated[str | None, FieldKind.DATE] = None
    items: Annotated[list[LineItem], FieldKind.ITEMS] = []
    # What separates the total from the sum of the items.
    discount: Annotated[Money | None, FieldKind.AMOUNT] = None
    shipping: Annotated[Money | None, FieldKind.AMOUNT] = None
    # Charged on top, not already in the item prices.
    additional_taxes: Annotated[Money | None, FieldKind.AMOUNT] = None


class CommercialProposalData(BaseModel):
    company: Annotated[str | None, FieldKind.NAME] = None
    services: Annotated[list[LineItem], FieldKind.ITEMS] = []
    total_price: Annotated[Money | None, FieldKind.AMOUNT] = None
    document_date: Annotated[str | None, FieldKind.DATE] = None
    expiration_date: Annotated[str | None, FieldKind.DATE] = None


CATEGORY_SCHEMAS: dict[DocumentCategory, type[BaseModel]] = {
    DocumentCategory.CONTRACT: ContractData,
    DocumentCategory.INVOICE: InvoiceData,
    DocumentCategory.COMMERCIAL_PROPOSAL: CommercialProposalData,
}


def field_kinds(category: DocumentCategory) -> dict[str, FieldKind]:
    """The declared kind of each field of ``category``, in schema order."""
    return {
        name: next(item for item in info.metadata if isinstance(item, FieldKind))
        for name, info in CATEGORY_SCHEMAS[category].model_fields.items()
    }
