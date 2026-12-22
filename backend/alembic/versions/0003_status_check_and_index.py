"""constrain execution status and index it

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-21
"""

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

CHECK = "ck_executions_status"
INDEX = "ix_executions_status"
STATUSES = "'pending', 'running', 'awaiting_review', 'completed', 'rejected', 'failed'"


def upgrade() -> None:
    op.create_check_constraint(CHECK, "executions", f"status IN ({STATUSES})")
    op.create_index(INDEX, "executions", ["status"])


def downgrade() -> None:
    op.drop_index(INDEX, table_name="executions")
    op.drop_constraint(CHECK, "executions", type_="check")
