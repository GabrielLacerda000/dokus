import pytest

from app.domain.documents.enums import FieldKind
from app.domain.documents.grounding import quotes_state_value


@pytest.mark.parametrize(
    ("kind", "value", "quotes"),
    [
        (FieldKind.AMOUNT, "1500.00", ["Total: R$ 1.500,00."]),
        (FieldKind.AMOUNT, "1500.00", ["Total: USD 1,500.00"]),
        (FieldKind.AMOUNT, "1500.00", ["total de 1500"]),
        (FieldKind.AMOUNT, "15000.00", ["R$15.000"]),
        (FieldKind.AMOUNT, "50.00", ["Desconto: -R$ 50,00"]),
        (FieldKind.DATE, "2026-03-05", ["Emissão: 05/03/2026"]),
        (FieldKind.DATE, "2026-03-05", ["Emissão: 5.3.26"]),
        (FieldKind.DATE, "2026-03-05", ["emitida em 5 de março de 2026"]),
        (FieldKind.DATE, "2026-03-01", ["a partir de 1º de Março de 2026"]),
        (FieldKind.DATE, "2026-03-05", ["ends on March 5th, 2026"]),
        (FieldKind.DATE, "2026-03-05", ["5 Mar 2026"]),
        (FieldKind.DATE, "2026-03-05", ["2026-03-05"]),
        (FieldKind.TAX_ID, "11.222.333/0001-81", ["CNPJ 11222333000181"]),
        (FieldKind.TAX_ID, "12ABC34501DE35", ["CNPJ: 12.abc.345/01de-35"]),
        (FieldKind.NAME, "Acme Ltda.", ["Emitente: ACME  LTDA"]),
        (
            FieldKind.NAME_LIST,
            ["Acme Ltda", "Beta S.A."],
            ["entre Acme Ltda", "e Beta S.A., adiante"],
        ),
        (FieldKind.ITEMS, [{"amount": "10.00"}, {"amount": None}], ["Papel .... 10,00"]),
        (FieldKind.TEXT, "Manutenção de software", ["prestará serviços de manutenção"]),
    ],
)
def test_quotes_that_state_the_value(kind, value, quotes):
    assert quotes_state_value(kind, value, quotes)


@pytest.mark.parametrize(
    ("kind", "value", "quotes"),
    [
        (FieldKind.AMOUNT, "1500.00", ["Total: R$ 1.800,00"]),
        (FieldKind.AMOUNT, "150.00", ["Total: R$ 1.150,00"]),
        (FieldKind.DATE, "2026-03-05", ["Emissão: 03/05/2026"]),
        (FieldKind.DATE, "2026-04-04", ["válida por 30 dias a partir de 05/03/2026"]),
        (FieldKind.TAX_ID, "11.222.333/0001-81", ["CNPJ do emitente"]),
        (FieldKind.NAME, "Acme Ltda", ["Emitente: Beta SA"]),
        (FieldKind.NAME, "Ana", ["Empresa: Banana Ltda"]),
        (FieldKind.NAME_LIST, ["Acme Ltda", "Beta SA"], ["entre Acme Ltda e outra"]),
        (FieldKind.ITEMS, [{"amount": "10.00"}, {"amount": "20.00"}], ["Papel .... 10,00"]),
    ],
)
def test_quotes_that_do_not_state_the_value(kind, value, quotes):
    assert not quotes_state_value(kind, value, quotes)
