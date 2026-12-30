"""index the window of the Usage budget

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-30
"""

from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None

INDEX = "ix_executions_created_at"


def upgrade() -> None:
    op.create_index(INDEX, "executions", ["created_at"])


def downgrade() -> None:
    op.drop_index(INDEX, table_name="executions")
