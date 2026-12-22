"""store only the upload's file name

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Strips everything up to the last "/" or "\": the name is resolved against STORAGE_DIR.
    op.execute(r"UPDATE documents SET file_path = regexp_replace(file_path, '^.*[/\\]', '')")


def downgrade() -> None:
    # The previous code read the column as a path; this restores the default layout.
    op.execute("UPDATE documents SET file_path = 'storage/uploads/' || file_path")
