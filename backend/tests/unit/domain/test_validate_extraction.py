import pytest

from app.domain.documents.enums import DocumentCategory as C
from app.domain.documents.schemas import Evidence
from app.domain.documents.validators import validate_extraction

CNPJ = "11.222.333/0001-81"
CPF = "529.982.247-25"


def contract(**overrides):
    data = {
        "parties": ["Acme Ltda", "Beta SA"],
        "subject": "Software maintenance",
        "total_amount": "1000.00",
        "start_date": "2024-01-01",
        "end_date": "2024-12-31",
        "duration": "12 months",
    }
    return {**data, **overrides}


def invoice(**overrides):
    data = {
        "issuer": "Acme Ltda",
        "recipient": "Beta SA",
        "issuer_tax_id": CNPJ,
        "total_amount": "300.00",
        "issue_date": "2024-03-10",
        "items": [
            {"description": "a", "amount": "100.00"},
            {"description": "b", "amount": "200.00"},
        ],
    }
    return {**data, **overrides}


def proposal(**overrides):
    data = {
        "company": "Acme Ltda",
        "services": [{"description": "Consulting", "amount": "500.00"}],
        "document_date": "2024-05-01",
        "expiration_date": "2024-06-01",
    }
    return {**data, **overrides}


def quote_of(value):
    """A quote that states ``value``."""
    if isinstance(value, list):
        return " ".join(
            str(entry.get("amount") if isinstance(entry, dict) else entry) for entry in value
        )
    return str(value)


def issues_for(category, data, evidence=(), pages=("",), **kwargs):
    """Validate with every populated field backed by evidence, unless ``evidence`` covers it."""
    given = list(evidence)
    backed = {e.field for e in given}
    filler = [
        Evidence(field=name, quote=quote_of(value), page=1)
        for name, value in data.items()
        if not (value is None or str(value).strip() in ("", "[]")) and name not in backed
    ]
    first, *rest = pages
    page = "\n".join([first, *(item.quote for item in filler)])
    return validate_extraction(category, data, given + filler, [page, *rest], **kwargs)


def fields(issues):
    return {i.field for i in issues}


@pytest.mark.parametrize(
    ("category", "data"),
    [(C.CONTRACT, contract()), (C.INVOICE, invoice()), (C.COMMERCIAL_PROPOSAL, proposal())],
)
def test_valid_extraction_has_no_issues(category, data):
    assert issues_for(category, data) == []


def test_unknown_category_has_nothing_to_validate():
    assert issues_for(C.UNKNOWN, {}) == []


@pytest.mark.parametrize(
    ("category", "data", "field"),
    [
        (C.CONTRACT, contract(parties=[]), "parties"),
        (C.CONTRACT, contract(subject=None), "subject"),
        (C.CONTRACT, contract(subject="  "), "subject"),
        (C.INVOICE, invoice(issuer=None), "issuer"),
        (C.INVOICE, invoice(issuer_tax_id=None), "issuer_tax_id"),
        (C.INVOICE, invoice(total_amount=None), "total_amount"),
        (C.INVOICE, invoice(issue_date=None), "issue_date"),
        (C.COMMERCIAL_PROPOSAL, proposal(company=None), "company"),
        (C.COMMERCIAL_PROPOSAL, proposal(services=[]), "services"),
        (C.COMMERCIAL_PROPOSAL, proposal(expiration_date=None), "expiration_date"),
    ],
)
def test_missing_required_field_is_an_issue(category, data, field):
    issues = issues_for(category, data)
    assert field in fields(issues)
    assert all("required" in i.reason for i in issues if i.field == field)


def test_invalid_date_is_an_issue_carrying_the_extracted_value():
    (issue,) = issues_for(C.CONTRACT, contract(start_date="2024-13-45", end_date=None))
    assert issue.field == "start_date"
    assert issue.extracted_value == "2024-13-45"


def test_negative_amount_is_an_issue():
    (issue,) = issues_for(C.CONTRACT, contract(total_amount="-5"))
    assert issue.field == "total_amount"
    assert issue.extracted_value == "-5"


def test_non_numeric_amount_is_an_issue():
    (issue,) = issues_for(C.CONTRACT, contract(total_amount="lots"))
    assert issue.field == "total_amount"


def test_invalid_tax_id_is_an_issue():
    (issue,) = issues_for(C.INVOICE, invoice(issuer_tax_id="11.222.333/0001-82"))
    assert issue.field == "issuer_tax_id"
    assert issue.extracted_value == "11.222.333/0001-82"


def test_valid_cpf_is_accepted_as_invoice_tax_id():
    assert issues_for(C.INVOICE, invoice(issuer_tax_id=CPF)) == []


def test_contract_end_before_start_is_an_issue():
    (issue,) = issues_for(C.CONTRACT, contract(start_date="2024-06-01", end_date="2024-01-01"))
    assert issue.field == "end_date"
    assert issue.extracted_value == "2024-01-01"


def test_contract_end_equal_to_start_is_an_issue():
    issues = issues_for(C.CONTRACT, contract(start_date="2024-06-01", end_date="2024-06-01"))
    assert fields(issues) == {"end_date"}


def test_invoice_total_must_equal_sum_of_items():
    (issue,) = issues_for(C.INVOICE, invoice(total_amount="999.00"))
    assert issue.field == "total_amount"
    assert issue.extracted_value == "999.00"


def test_invoice_without_items_skips_the_total_check():
    assert issues_for(C.INVOICE, invoice(items=[])) == []


def test_invoice_total_matches_sum_despite_float_noise():
    items = [{"amount": 0.1}, {"amount": 0.2}]
    assert issues_for(C.INVOICE, invoice(total_amount=0.3, items=items)) == []


def test_proposal_expiration_must_be_after_document_date():
    (issue,) = issues_for(C.COMMERCIAL_PROPOSAL, proposal(expiration_date="2024-04-01"))
    assert issue.field == "expiration_date"


def test_proposal_expiration_in_the_past_relative_to_today_is_fine():
    assert issues_for(C.COMMERCIAL_PROPOSAL, proposal(expiration_date="2024-05-02")) == []


PAGES = ["Contract between Acme\nLtda and Beta.", "Total:   R$ 1.000,00"]


def test_evidence_found_after_whitespace_and_case_normalisation_passes():
    ev = [Evidence(field="parties", quote="ACME  ltda AND beta", page=1)]
    assert issues_for(C.CONTRACT, contract(parties=["Acme Ltda", "Beta"]), ev, PAGES) == []


def test_evidence_quote_not_on_cited_page_is_an_issue():
    ev = [Evidence(field="total_amount", quote="R$ 1.000,00", page=1)]
    (issue,) = issues_for(C.CONTRACT, contract(), ev, PAGES)
    assert issue.field == "total_amount"
    assert issue.extracted_value == "1000.00"
    assert "page 1" in issue.reason


def test_evidence_quote_on_a_different_page_is_an_issue():
    ev = [Evidence(field="total_amount", quote="Total: R$ 1.000,00", page=1)]
    assert fields(issues_for(C.CONTRACT, contract(), ev, PAGES)) == {"total_amount"}


def test_evidence_citing_a_nonexistent_page_is_an_issue():
    ev = [Evidence(field="subject", quote="anything", page=9)]
    (issue,) = issues_for(C.CONTRACT, contract(), ev, PAGES)
    assert issue.field == "subject"
    assert issue.extracted_value == "Software maintenance"


def test_a_populated_field_without_evidence_is_an_issue():
    ev = [Evidence(field="parties", quote="Acme Ltda, Beta SA", page=1)]
    issues = validate_extraction(C.CONTRACT, contract(), ev, ["Acme Ltda, Beta SA"])
    assert fields(issues) == {"subject", "total_amount", "start_date", "end_date", "duration"}
    assert all(i.reason == "no supporting evidence" for i in issues)
    assert next(i for i in issues if i.field == "subject").extracted_value == "Software maintenance"


def test_a_blank_field_does_not_need_evidence():
    data = contract(total_amount=None, start_date=None, end_date=None, duration=None)
    ev = [
        Evidence(field="parties", quote="Acme Ltda, Beta SA", page=1),
        Evidence(field="subject", quote="", page=1),
    ]
    assert validate_extraction(C.CONTRACT, data, ev, ["Acme Ltda, Beta SA"]) == []


def test_evidence_for_a_field_that_is_not_in_the_data_is_an_issue():
    data = contract(duration=None)
    ev = [Evidence(field="duration", quote="12 months", page=1)]
    issues = issues_for(C.CONTRACT, data, ev, ["12 months"])
    (issue,) = issues
    assert issue.field == "duration"
    assert "not in the extracted data" in issue.reason


def test_evidence_for_an_unknown_field_name_is_an_issue():
    ev = [Evidence(field="colour", quote="blue", page=1)]
    (issue,) = issues_for(C.CONTRACT, contract(), ev, ["blue"])
    assert issue.field == "colour"


def test_human_provided_fields_do_not_need_evidence():
    ev = [Evidence(field="subject", quote="", page=1)]
    data = contract(parties=["Acme"], total_amount=None, start_date=None, end_date=None)
    data["duration"] = None
    issues = validate_extraction(C.CONTRACT, data, ev, ["x"], human_fields=["parties"])
    assert issues == []


def test_invoice_total_accounts_for_discount_shipping_and_added_taxes():
    data = invoice(
        total_amount="325.00", discount="10.00", shipping="20.00", additional_taxes="15.00"
    )
    evidence = [
        Evidence(field="discount", quote="Desconto: 10,00", page=1),
        Evidence(field="shipping", quote="Frete: 20,00", page=1),
        Evidence(field="additional_taxes", quote="IPI: 15,00", page=1),
    ]
    page = "\n".join(item.quote for item in evidence)

    assert issues_for(C.INVOICE, data, evidence, [page]) == []


def test_invoice_total_ignoring_the_discount_is_an_issue():
    ev = [Evidence(field="discount", quote="Desconto: 10,00", page=1)]
    (issue,) = issues_for(C.INVOICE, invoice(discount="10.00"), ev, ["Desconto: 10,00"])
    assert issue.field == "total_amount"


@pytest.mark.parametrize(("total", "valid"), [("300.01", True), ("300.02", False)])
def test_invoice_total_tolerates_one_cent(total, valid):
    assert (issues_for(C.INVOICE, invoice(total_amount=total)) == []) is valid


def test_negative_discount_is_an_issue():
    assert "discount" in fields(issues_for(C.INVOICE, invoice(discount="-10")))


def test_a_quote_on_the_page_that_states_another_value_is_an_issue():
    ev = [Evidence(field="total_amount", quote="Total: R$ 1.800,00", page=1)]
    data = contract(total_amount="1500.00")

    (issue,) = issues_for(C.CONTRACT, data, ev, ["Total: R$ 1.800,00"])

    assert issue.field == "total_amount"
    assert issue.reason == "evidence quote does not state the extracted value"


def adjusted_invoice(page, quote, **overrides):
    """Issues of an invoice with items 1000 and 500, its Adjustment quoted from ``page``."""
    data = invoice(
        items=[
            {"description": "Item A", "amount": "1000.00"},
            {"description": "Item B", "amount": "500.00"},
        ],
        **overrides,
    )
    adjustment = next(n for n in ("discount", "shipping", "additional_taxes") if n in overrides)
    evidence = [
        Evidence(field="items", quote="Item A ... 1.000,00", page=1),
        Evidence(field="items", quote="Item B ... 500,00", page=1),
        Evidence(field=adjustment, quote=quote, page=1),
    ]
    text = f"Item A ... 1.000,00\nItem B ... 500,00\n{page}"
    return issues_for(C.INVOICE, data, evidence, [text])


def test_an_item_price_passed_off_as_shipping_is_an_issue():
    (issue,) = adjusted_invoice(
        "Item C ... 300,00",
        "Item C ... 300,00",
        total_amount="1800.00",
        shipping="300.00",
    )

    assert issue.field == "shipping"
    assert issue.reason == "no line on the cited page names this value as this adjustment"
    assert issue.extracted_value == "300.00"


@pytest.mark.parametrize(
    ("field", "total", "line"),
    [
        ("discount", "1200.00", "Desconto: R$ 300,00"),
        ("discount", "1200.00", "ABATIMENTO 300,00"),
        ("shipping", "1800.00", "Frete: R$ 300,00"),
        ("shipping", "1800.00", "Taxa de entrega .... 300,00"),
        ("shipping", "1800.00", "Transporte: 300,00"),
        ("additional_taxes", "1800.00", "Imposto: 300,00"),
        ("additional_taxes", "1800.00", "Tributo adicional: 300,00"),
        ("additional_taxes", "1800.00", "IPI (20%): 300,00"),
        ("additional_taxes", "1800.00", "ICMS-ST: 300,00"),
        ("additional_taxes", "1800.00", "ISS 300,00"),
    ],
)
def test_a_labelled_adjustment_line_has_no_issues(field, total, line):
    assert adjusted_invoice(line, line, total_amount=total, **{field: "300.00"}) == []


@pytest.mark.parametrize(
    ("field", "line"),
    [
        ("additional_taxes", "Taxa de instalação: 300,00"),
        ("additional_taxes", "Comissão: 300,00"),  # "iss" only inside a word
        ("shipping", "Desconto: 300,00"),  # the word of another kind
        ("shipping", "Frete\n300,00"),  # label and value on different lines
    ],
)
def test_a_line_that_does_not_name_the_adjustment_is_an_issue(field, line):
    issues = adjusted_invoice(line, line, total_amount="1800.00", **{field: "300.00"})

    assert fields(issues) == {field}


def test_an_adjustment_quoted_from_the_line_of_an_item_is_an_issue():
    data = invoice(
        total_amount="600.00",
        shipping="300.00",
        items=[{"description": "Entrega de móveis", "amount": "300.00"}],
    )
    line = "Entrega de móveis ... 300,00"
    evidence = [
        Evidence(field="items", quote="entrega de  móveis ... 300,00", page=1),
        Evidence(field="shipping", quote=line, page=1),
    ]

    (issue,) = issues_for(C.INVOICE, data, evidence, [line])

    assert issue.field == "shipping"


def test_the_adjustment_line_must_be_on_the_cited_page():
    data = invoice(total_amount="600.00", shipping="300.00")
    evidence = [Evidence(field="shipping", quote="Valor: 300,00", page=1)]

    issues = issues_for(C.INVOICE, data, evidence, ["Valor: 300,00", "Frete: 300,00"])

    assert fields(issues) == {"shipping"}


def test_a_naming_line_the_adjustment_quote_does_not_touch_is_an_issue():
    issues = adjusted_invoice(
        "Item C 300,00\nEndereço de entrega: Rua das Flores, 300",
        "Item C 300,00",
        total_amount="1800.00",
        shipping="300.00",
    )

    assert fields(issues) == {"shipping"}


def shipping_and_items(page, items, shipping="500.00", total="1000.00"):
    """Issues of an invoice whose items are ``(amount, quote)`` and whose shipping is labelled."""
    data = invoice(
        total_amount=total,
        shipping=shipping,
        items=[{"description": "x", "amount": amount} for amount, _ in items],
    )
    evidence = [Evidence(field="items", quote=quote, page=1) for _, quote in items]
    frete = next(line for line in page.splitlines() if line.startswith("Frete"))
    evidence.append(Evidence(field="shipping", quote=frete, page=1))
    return issues_for(C.INVOICE, data, evidence, [page])


@pytest.mark.parametrize(
    ("amount", "quote", "shipping", "total", "line"),
    [
        ("50.00", "50,00", "150.00", "200.00", "Frete: R$ 150,00"),
        ("500.00", "500,00", "1500.00", "2000.00", "Frete: R$ 1.500,00"),
    ],
)
def test_an_item_quote_inside_a_longer_number_does_not_claim_its_line(
    amount, quote, shipping, total, line
):
    page = f"Item A ... {quote}\n{line}"

    assert shipping_and_items(page, [(amount, quote)], shipping, total) == []


@pytest.mark.parametrize(
    "page", ["Item A ... 500,00\nFrete: 500,00", "Frete: 500,00\nItem A 500,00"]
)
def test_an_amount_only_item_quote_leaves_the_labelled_line_to_the_adjustment(page):
    assert shipping_and_items(page, [("500.00", "500,00")]) == []


def test_two_items_of_the_same_amount_claim_two_lines():
    page = "Item A 500,00\nFrete: 500,00"
    items = [("500.00", "500,00"), ("500.00", "500,00")]

    issues = shipping_and_items(page, items, total="1500.00")

    assert fields(issues) == {"shipping"}


@pytest.mark.parametrize(
    ("field", "total", "line"),
    [
        ("discount", "1200.00", "Descontos: 300,00"),
        ("discount", "1200.00", "Abatimentos: 300,00"),
        ("shipping", "1800.00", "Fretes: 300,00"),
        ("shipping", "1800.00", "Entregas: 300,00"),
        ("shipping", "1800.00", "Transportes: 300,00"),
        ("additional_taxes", "1800.00", "Impostos: 300,00"),
        ("additional_taxes", "1800.00", "Tributos: 300,00"),
        ("additional_taxes", "1800.00", "I.P.I.: 300,00"),
        ("additional_taxes", "1800.00", "I.C.M.S. 300,00"),
        ("additional_taxes", "1800.00", "I.S.S: 300,00"),
    ],
)
def test_plural_and_dotted_forms_name_the_adjustment(field, total, line):
    assert adjusted_invoice(line, line, total_amount=total, **{field: "300.00"}) == []
