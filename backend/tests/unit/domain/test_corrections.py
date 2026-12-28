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
