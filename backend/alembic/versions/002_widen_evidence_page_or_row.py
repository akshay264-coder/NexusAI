"""Widen evidence_items.page_or_row for PostgreSQL compatibility.

Revision ID: 002_widen_page_or_row
Revises: 001_baseline
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa

revision = "002_widen_page_or_row"
down_revision = "001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("evidence_items") as batch_op:
        batch_op.alter_column(
            "page_or_row",
            existing_type=sa.String(50),
            type_=sa.String(255),
            existing_nullable=True,
        )


def downgrade() -> None:
    with op.batch_alter_table("evidence_items") as batch_op:
        batch_op.alter_column(
            "page_or_row",
            existing_type=sa.String(255),
            type_=sa.String(50),
            existing_nullable=True,
        )
