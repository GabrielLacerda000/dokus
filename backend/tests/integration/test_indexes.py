"""Indexes the migrations create for the queries that run on every poll."""

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("name", "columns"),
    [
        ("ix_executions_document_latest", "(document_id, created_at DESC, id DESC)"),
        ("ix_documents_newest_first", "(created_at DESC, id)"),
    ],
)
async def test_migrating_creates_the_index(client, db_schema, name, columns):
    async with client._transport.app.state.engine.connect() as conn:
        definition = await conn.scalar(
            text(
                "SELECT indexdef FROM pg_indexes WHERE schemaname = :schema AND indexname = :name"
            ),
            {"schema": db_schema, "name": name},
        )

    assert definition is not None
    assert columns in definition
