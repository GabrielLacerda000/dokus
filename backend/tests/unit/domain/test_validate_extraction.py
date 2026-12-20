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


def issues_for(category, data, evidence=(), pages=("",)):
    return validate_extraction(category, data, list(evidence), list(pages))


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
    assert issues_for(C.CONTRACT, contract(), ev, PAGES) == []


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
