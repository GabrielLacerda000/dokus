"""Data contracts for extracted Document data.

Dates are ISO strings (YYYY-MM-DD) and amounts are decimals. Dates stay as strings on
purpose: an LLM-produced "2024-13-45" must surface as an Issue during validation instead
of failing schema parsing.
"""

from decimal import Decimal
from typing import Any

from pydantic import BaseModel


class Evidence(BaseModel):
    """Literal quote from the Document backing one extracted field."""

    field: str
    quote: str
    page: int  # 1-based


class Issue(BaseModel):
    """A field that failed deterministic validation."""

    field: str
    reason: str
    extracted_value: Any = None


class LineItem(BaseModel):
    description: str | None = None
    amount: Decimal | None = None


class ContractData(BaseModel):
    parties: list[str] = []
    subject: str | None = None
    total_amount: Decimal | None = None
    start_date: str | None = None
    end_date: str | None = None
    duration: str | None = None


class InvoiceData(BaseModel):
    issuer: str | None = None
    recipient: str | None = None
    issuer_tax_id: str | None = None
    total_amount: Decimal | None = None
    issue_date: str | None = None
    items: list[LineItem] = []


class CommercialProposalData(BaseModel):
    company: str | None = None
    services: list[LineItem] = []
    total_price: Decimal | None = None
    document_date: str | None = None
    expiration_date: str | None = None
