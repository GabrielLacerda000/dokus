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
    assert issues_for(C.INVOICE, data) == []


def test_invoice_total_ignoring_the_discount_is_an_issue():
    (issue,) = issues_for(C.INVOICE, invoice(discount="10.00"))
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
