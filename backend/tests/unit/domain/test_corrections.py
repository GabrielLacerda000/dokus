from app.domain.documents.corrections import apply_corrections
from app.domain.documents.enums import DocumentCategory
from app.domain.documents.schemas import Evidence
from app.domain.documents.validators import validate_extraction


def test_a_quote_for_a_field_the_category_lacks_does_not_block_corrections():
    pages = ["Contrato entre A e B. Objeto: limpeza."]
    data = {"parties": ["A", "B"], "subject": None}
    evidence = [
        Evidence(field="parties", quote="entre A e B", page=1),
        Evidence(field="signature", quote="Contrato", page=1),
    ]

    result = apply_corrections(
        DocumentCategory.CONTRACT, data, evidence, pages, {"subject": "limpeza"}
    )

    assert result.issues == []
    assert [item.field for item in result.evidence] == ["parties"]


def test_quotes_for_the_entries_of_a_list_back_the_list_field():
    pages = ["Papel A4 ..... 10,00"]
    data = {"items": [{"description": "Papel A4", "amount": "10.00"}]}
    evidence = [
        Evidence(field="items.0.description", quote="Papel A4", page=1),
        Evidence(field="items[0].amount", quote="10,00", page=1),
    ]

    issues = validate_extraction(DocumentCategory.INVOICE, data, evidence, pages)

    assert [item.field for item in evidence] == ["items", "items"]
    assert [issue for issue in issues if issue.field.startswith("items")] == []


def test_a_corrected_adjustment_needs_no_evidence():
    pages = ["Acme Ltda\nBeta SA\n11.222.333/0001-81\n10/03/2024\nItem ... 1.000,00\n1.300,00"]
    data = {
        "issuer": "Acme Ltda",
        "recipient": "Beta SA",
        "issuer_tax_id": "11.222.333/0001-81",
        "total_amount": "1300.00",
        "issue_date": "2024-03-10",
        "items": [{"description": "Item", "amount": "1000.00"}],
        "shipping": "300.00",
    }
    quotes = {
        "issuer": "Acme Ltda",
        "recipient": "Beta SA",
        "issuer_tax_id": "11.222.333/0001-81",
        "total_amount": "1.300,00",
        "issue_date": "10/03/2024",
        "items": "Item ... 1.000,00",
        "shipping": "1.300,00",
    }
    evidence = [Evidence(field=name, quote=quote, page=1) for name, quote in quotes.items()]

    result = apply_corrections(
        DocumentCategory.INVOICE, data, evidence, pages, {"shipping": "300.00"}
    )

    assert result.issues == []
