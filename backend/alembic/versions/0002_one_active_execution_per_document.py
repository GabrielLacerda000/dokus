"""allow only one active execution per document

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-21
"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

INDEX = "uq_executions_one_active_per_document"


def upgrade() -> None:
    op.create_index(
        INDEX,
        "executions",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'running', 'awaiting_review')"),
    )


def downgrade() -> None:
    op.drop_index(INDEX, table_name="executions")
