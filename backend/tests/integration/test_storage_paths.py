"""The stored file must be found whatever the working directory or the storage location."""

import shutil

import pytest
from sqlalchemy import text

from app.ai.schemas import Classification, Summary
from app.core import config
from tests.integration.test_reprocess import upload, use_llm

pytestmark = pytest.mark.integration


async def reprocess(client, document: dict) -> str:
    use_llm(client, Classification(category="unknown"), Summary(text="Receita."))
    new = (await client.post(f"/api/documents/{document['id']}/executions")).json()
    return (await client.get(f"/api/executions/{new['id']}")).json()["status"]


async def upload_unknown(client) -> dict:
    use_llm(client, Classification(category="unknown"), Summary(text="Receita."))
    return await upload(client)


def use_storage(client, storage_dir) -> None:
    state = client._transport.app.state
    state.settings = state.settings.model_copy(update={"storage_dir": storage_dir})


async def test_a_relative_storage_dir_does_not_depend_on_the_working_directory(
    client, tmp_path, monkeypatch
):
    monkeypatch.setattr(config, "BACKEND_DIR", tmp_path / "backend")
    use_storage(client, config.Settings(storage_dir="storage").storage_dir)
    document = await upload_unknown(client)

    (tmp_path / "elsewhere").mkdir()
    monkeypatch.chdir(tmp_path / "elsewhere")

    assert await reprocess(client, document) == "completed"


async def test_only_the_file_name_is_stored_so_the_storage_can_move(client, storage_dir, tmp_path):
    document = await upload_unknown(client)
    async with client._transport.app.state.engine.connect() as conn:
        stored = await conn.scalar(
            text("SELECT file_path FROM documents WHERE id = :id"), {"id": document["id"]}
        )
    assert stored == f"{document['id']}.txt"

    shutil.move(storage_dir, tmp_path / "moved")
    use_storage(client, tmp_path / "moved")

    assert await reprocess(client, document) == "completed"
