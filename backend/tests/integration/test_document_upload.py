import uuid

import pytest
from sqlalchemy import text

from tests.integration.pdfs import scanned_pdf, text_pdf

pytestmark = pytest.mark.integration


async def add_execution(client, document_id: str, status: str) -> None:
    """No endpoint changes an Execution yet (workflow tickets), so insert a newer one."""
    async with client._transport.app.state.engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO executions (id, document_id, thread_id, status) "
                "VALUES (:id, :document_id, :thread_id, :status)"
            ),
            {
                "id": uuid.uuid4(),
                "document_id": uuid.UUID(document_id),
                "thread_id": uuid.uuid4().hex,
                "status": status,
            },
        )


async def test_uploading_a_txt_document_returns_202_with_a_pending_execution(client):
    response = await client.post(
        "/api/documents",
        files={"file": ("contrato.txt", b"Contrato de prestacao de servicos.", "text/plain")},
    )

    assert response.status_code == 202
    body = response.json()
    assert body["filename"] == "contrato.txt"
    assert body["status"] == "pending"
    assert body["execution_id"]


async def test_uploading_a_pdf_with_selectable_text_returns_202(client):
    response = await client.post(
        "/api/documents",
        files={"file": ("nota.pdf", text_pdf("Invoice 123"), "application/pdf")},
    )

    assert response.status_code == 202
    body = response.json()
    assert body["mime_type"] == "application/pdf"
    assert body["status"] == "pending"


async def test_a_scanned_pdf_is_rejected_with_422(client):
    response = await client.post(
        "/api/documents",
        files={"file": ("scan.pdf", scanned_pdf(), "application/pdf")},
    )

    assert response.status_code == 422
    assert "scanned" in response.json()["detail"]
    assert (await client.get("/api/documents")).json() == []


async def test_a_file_over_10_mb_is_rejected(client):
    response = await client.post(
        "/api/documents",
        files={"file": ("big.txt", b"a" * (10 * 1024 * 1024 + 1), "text/plain")},
    )

    assert response.status_code == 413
    assert "10 MB" in response.json()["detail"]


@pytest.mark.parametrize(
    ("filename", "declared_type", "content"),
    [
        ("renamed.pdf", "application/pdf", b"\x89PNG\r\n\x1a\n\x00\x00\x00binary"),
        ("renamed.txt", "text/plain", b"PK\x03\x04\x00\x00zipdata"),
        ("latin1.txt", "text/plain", "caf\xe9 \xff".encode("latin-1")),
        ("empty.txt", "text/plain", b"   \n"),
    ],
)
async def test_files_that_are_not_pdf_or_text_by_content_are_rejected_with_422(
    client, filename, declared_type, content
):
    response = await client.post(
        "/api/documents", files={"file": (filename, content, declared_type)}
    )

    assert response.status_code == 422


async def test_a_txt_file_wrongly_named_pdf_is_still_accepted_as_text(client):
    response = await client.post(
        "/api/documents", files={"file": ("notes.pdf", b"plain words", "application/pdf")}
    )

    assert response.status_code == 202
    assert response.json()["mime_type"] == "text/plain"


async def test_original_filename_is_only_in_the_database_stored_file_has_a_generated_name(
    client, storage_dir
):
    response = await client.post(
        "/api/documents",
        files={"file": ("../../segredo do cliente.txt", b"conteudo", "text/plain")},
    )

    document_id = response.json()["id"]
    stored = [p for p in storage_dir.rglob("*") if p.is_file()]
    assert [p.name for p in stored] == [f"{document_id}.txt"]
    assert stored[0].read_bytes() == b"conteudo"
    assert storage_dir in stored[0].parents


async def test_documents_can_be_listed_and_fetched(client):
    first = (
        await client.post("/api/documents", files={"file": ("a.txt", b"one", "text/plain")})
    ).json()
    second = (
        await client.post("/api/documents", files={"file": ("b.txt", b"two", "text/plain")})
    ).json()

    listed = (await client.get("/api/documents")).json()
    assert [d["filename"] for d in listed] == ["b.txt", "a.txt"]
    assert {d["status"] for d in listed} == {"pending"}

    detail = (await client.get(f"/api/documents/{first['id']}")).json()
    assert detail["filename"] == "a.txt"
    assert detail["execution_id"] == first["execution_id"]
    assert detail["id"] != second["id"]


async def test_fetching_an_unknown_document_returns_404(client):
    response = await client.get("/api/documents/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404


async def test_document_status_derives_from_its_latest_execution(client):
    uploaded = (
        await client.post("/api/documents", files={"file": ("a.txt", b"one", "text/plain")})
    ).json()
    await add_execution(client, uploaded["id"], "completed")

    detail = (await client.get(f"/api/documents/{uploaded['id']}")).json()

    assert detail["status"] == "completed"
    assert detail["execution_id"] != uploaded["execution_id"]
    assert (await client.get("/api/documents")).json()[0]["status"] == "completed"
