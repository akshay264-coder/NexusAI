"""Initial production schema with auth, documents, jobs, and indexes.

Revision ID: 001_baseline
Revises:
Create Date: 2026-12-11
"""
from alembic import op
from backend.app.core.database import Base
import backend.app.models.investigation  # noqa: F401

revision = "001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    pass
