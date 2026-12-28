import pytest
from pydantic import ValidationError

from app.ai.schemas import ContractExtraction
from app.domain.documents.schemas import (
    CommercialProposalData,
    ContractData,
    InvoiceData,
    LineItem,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("15.000,00", "15000.00"),
        ("48000,00", "48000.00"),
        ("R$ 1.234.567,89", "1234567.89"),
        ("R$\xa0380,5", "380.5"),
        ("-1.200,00", "-1200.00"),
        ("15.000", "15000"),
        ("48000.00", "48000.00"),
        ("600", "600"),
    ],
)
def test_amounts_accept_brazilian_and_plain_formats(raw, expected):
    assert str(ContractData(total_amount=raw).total_amount) == expected


@pytest.mark.parametrize("raw", ["not a number", "15,000", "15,000.00", "1.50,00"])
def test_ambiguous_or_invalid_amounts_are_still_refused(raw):
    with pytest.raises(ValidationError):
        ContractData(total_amount=raw)


def test_every_money_field_uses_the_same_parsing():
    assert LineItem(amount="1.000,50").amount == InvoiceData(total_amount="1000.50").total_amount
    assert str(CommercialProposalData(total_price="2.500,00").total_price) == "2500.00"


def test_llm_output_with_brazilian_amount_is_parsed():
    parsed = ContractExtraction.model_validate_json('{"data": {"total_amount": "15.000,00"}}')

    assert str(parsed.data.total_amount) == "15000.00"
