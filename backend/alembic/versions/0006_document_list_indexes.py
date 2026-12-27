"""index the reads of the Document list

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-26
"""

import sqlalchemy as sa

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

INDEX = "ix_executions_document_latest"
# Without it the first page of the list sorts the whole archive.
DOCUMENTS_INDEX = "ix_documents_newest_first"


def upgrade() -> None:
    op.create_index(
        INDEX, "executions", ["document_id", sa.text("created_at DESC"), sa.text("id DESC")]
    )
    op.create_index(DOCUMENTS_INDEX, "documents", [sa.text("created_at DESC"), "id"])


def downgrade() -> None:
    op.drop_index(DOCUMENTS_INDEX, table_name="documents")
    op.drop_index(INDEX, table_name="executions")
