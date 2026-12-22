"""Add runtime_settings table for persisted LLM mode/provider configuration.

Revision ID: 003_add_runtime_settings
Revises: 002_widen_page_or_row
Create Date: 2026-12-22
"""
from alembic import op
import sqlalchemy as sa

revision = "003_add_runtime_settings"
down_revision = "002_widen_page_or_row"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "runtime_settings" not in inspector.get_table_names():
        op.create_table(
            "runtime_settings",
            sa.Column("key", sa.String(length=64), primary_key=True),
            sa.Column("value", sa.JSON(), nullable=False),
            sa.Column("updated_by", sa.String(length=255), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if "runtime_settings" in inspector.get_table_names():
        op.drop_table("runtime_settings")
