"""Every refusal the API raises on purpose carries a code from ``ErrorCode``."""

import pytest

from tests.integration.pdfs import scanned_pdf

MISSING = "00000000-0000-0000-0000-000000000000"


async def upload(client, content: bytes, name: str = "a.txt"):
    return await client.post("/api/documents", files={"file": (name, content, "text/plain")})


@pytest.mark.parametrize(
    ("content", "status", "code"),
    [
        (b"\x89PNG\r\n\x1a\n\x00\x00binary", 422, "unsupported_file_type"),
        ("caf\xe9 \xff".encode("latin-1"), 422, "unsupported_file_type"),
        (b"%PDF-1.7 broken", 422, "pdf_unreadable"),
        (scanned_pdf(), 422, "pdf_without_text"),
        (b"   \n", 422, "empty_text"),
    ],
)
async def test_a_refused_file_says_why_with_a_code(client, content, status, code):
    response = await upload(client, content)

    assert response.status_code == status
    detail = response.json()["detail"]
    assert detail["code"] == code
    assert detail["message"]
    assert detail["params"] == {}


async def test_a_file_that_is_too_large_reports_the_limit(client):
    client._transport.app.state.settings.max_upload_bytes = 100

    response = await upload(client, b"a" * 101)

    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "file_too_large"
    assert response.json()["detail"]["params"] == {"max_bytes": 100}


async def test_a_document_with_too_much_text_reports_its_length_and_the_limit(client):
    response = await upload(client, b"a" * 60_001)

    assert response.status_code == 413
    detail = response.json()["detail"]
    assert detail["code"] == "text_too_long"
    assert detail["params"] == {"characters": 60_001, "max_characters": 60_000}
    assert (await client.get("/api/documents")).json()["items"] == []


async def test_a_document_at_the_text_limit_is_accepted(client):
    response = await upload(client, b"a" * 60_000)

    assert response.status_code == 202


@pytest.mark.parametrize(
    ("method", "url", "status", "code"),
    [
        ("GET", "/api/documents?cursor=nonsense", 422, "invalid_cursor"),
        ("GET", f"/api/documents/{MISSING}", 404, "document_not_found"),
        ("POST", f"/api/documents/{MISSING}/executions", 404, "document_not_found"),
        ("GET", f"/api/executions/{MISSING}", 404, "execution_not_found"),
        ("GET", f"/api/executions/{MISSING}/result", 404, "execution_not_found"),
        ("GET", f"/api/executions/{MISSING}/review", 404, "execution_not_found"),
    ],
)
async def test_a_refused_request_carries_its_code(client, method, url, status, code):
    response = await client.request(method, url)

    assert response.status_code == status
    assert response.json()["detail"]["code"] == code


async def test_a_decision_on_an_unknown_execution_carries_its_code(client):
    response = await client.post(f"/api/executions/{MISSING}/review", json={"decision": "approve"})

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "execution_not_found"


async def test_an_execution_in_another_status_refuses_with_its_code(client):
    # With no API key in tests the Execution fails, so it has no result and no Review.
    document = (await upload(client, b"words")).json()
    url = f"/api/executions/{document['execution_id']}"

    result = await client.get(f"{url}/result")
    review = await client.get(f"{url}/review")
    decision = await client.post(f"{url}/review", json={"decision": "approve"})

    assert [r.status_code for r in (result, review, decision)] == [409, 409, 409]
    assert [r.json()["detail"]["code"] for r in (result, review, decision)] == [
        "result_not_ready",
        "not_awaiting_review",
        "not_awaiting_review",
    ]
