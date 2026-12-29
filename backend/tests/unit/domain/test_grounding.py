import pytest

from app.domain.documents.grounding import quotes_state_value


@pytest.mark.parametrize(
    ("field", "value", "quotes"),
    [
        ("total_amount", "1500.00", ["Total: R$ 1.500,00."]),
        ("total_amount", "1500.00", ["Total: USD 1,500.00"]),
        ("total_amount", "1500.00", ["total de 1500"]),
        ("total_price", "15000.00", ["R$15.000"]),
        ("discount", "50.00", ["Desconto: -R$ 50,00"]),
        ("issue_date", "2026-03-05", ["Emissão: 05/03/2026"]),
        ("issue_date", "2026-03-05", ["Emissão: 5.3.26"]),
        ("issue_date", "2026-03-05", ["emitida em 5 de março de 2026"]),
        ("start_date", "2026-03-01", ["a partir de 1º de Março de 2026"]),
        ("end_date", "2026-03-05", ["ends on March 5th, 2026"]),
        ("end_date", "2026-03-05", ["5 Mar 2026"]),
        ("document_date", "2026-03-05", ["2026-03-05"]),
        ("issuer_tax_id", "11.222.333/0001-81", ["CNPJ 11222333000181"]),
        ("issuer_tax_id", "12ABC34501DE35", ["CNPJ: 12.abc.345/01de-35"]),
        ("issuer", "Acme Ltda.", ["Emitente: ACME  LTDA"]),
        ("parties", ["Acme Ltda", "Beta S.A."], ["entre Acme Ltda", "e Beta S.A., adiante"]),
        ("items", [{"amount": "10.00"}, {"amount": None}], ["Papel .... 10,00"]),
        ("subject", "Manutenção de software", ["prestará serviços de manutenção"]),
    ],
)
def test_quotes_that_state_the_value(field, value, quotes):
    assert quotes_state_value(field, value, quotes)


@pytest.mark.parametrize(
    ("field", "value", "quotes"),
    [
        ("total_amount", "1500.00", ["Total: R$ 1.800,00"]),
        ("total_amount", "150.00", ["Total: R$ 1.150,00"]),
        ("issue_date", "2026-03-05", ["Emissão: 03/05/2026"]),
        ("expiration_date", "2026-04-04", ["válida por 30 dias a partir de 05/03/2026"]),
        ("issuer_tax_id", "11.222.333/0001-81", ["CNPJ do emitente"]),
        ("issuer", "Acme Ltda", ["Emitente: Beta SA"]),
        ("company", "Ana", ["Empresa: Banana Ltda"]),
        ("parties", ["Acme Ltda", "Beta SA"], ["entre Acme Ltda e outra"]),
        ("items", [{"amount": "10.00"}, {"amount": "20.00"}], ["Papel .... 10,00"]),
    ],
)
def test_quotes_that_do_not_state_the_value(field, value, quotes):
    assert not quotes_state_value(field, value, quotes)
