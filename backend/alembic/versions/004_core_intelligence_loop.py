"""Add tables for uploaded data sources, synthesis runs, feedback, and scenario snapshots.

Revision ID: 004_core_intelligence_loop
Revises: 003_add_runtime_settings
Create Date: 2026-12-22
"""
from alembic import op
import sqlalchemy as sa

revision = "004_core_intelligence_loop"
down_revision = "003_add_runtime_settings"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "uploaded_data_sources" not in tables:
        op.create_table(
            "uploaded_data_sources",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("file_type", sa.String(length=16), nullable=False),
            sa.Column("sha256_hash", sa.String(length=64), nullable=False),
            sa.Column("size_bytes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("row_or_page_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="ingested"),
            sa.Column("entity_mapping", sa.JSON(), nullable=True),
            sa.Column("uploaded_by", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_uploaded_data_sources_sha256_hash", "uploaded_data_sources", ["sha256_hash"])

    if "uploaded_data_records" not in tables:
        op.create_table(
            "uploaded_data_records",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "source_id",
                sa.String(length=36),
                sa.ForeignKey("uploaded_data_sources.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("page_or_row", sa.String(length=255), nullable=False),
            sa.Column("record_index", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("payload_json", sa.JSON(), nullable=True),
            sa.Column("text_chunk", sa.Text(), nullable=True),
            sa.Column("vector_chunk_id", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_uploaded_data_records_source_id", "uploaded_data_records", ["source_id"])
        op.create_index("ix_uploaded_data_records_page_or_row", "uploaded_data_records", ["page_or_row"])

    if "synthesis_runs" not in tables:
        op.create_table(
            "synthesis_runs",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("prompt", sa.Text(), nullable=False),
            sa.Column("output_text", sa.Text(), nullable=False, server_default=""),
            sa.Column("citations_json", sa.JSON(), nullable=True),
            sa.Column("llm_mode", sa.String(length=32), nullable=False, server_default="demo"),
            sa.Column("provider", sa.String(length=64), nullable=False, server_default="demo-deterministic"),
            sa.Column("model", sa.String(length=128), nullable=False, server_default="deterministic-rule-engine-v1"),
            sa.Column("latency_ms", sa.Float(), nullable=True),
            sa.Column("token_count", sa.Integer(), nullable=True),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="completed"),
            sa.Column("created_by", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )

    if "synthesis_feedback" not in tables:
        op.create_table(
            "synthesis_feedback",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column(
                "run_id",
                sa.String(length=36),
                sa.ForeignKey("synthesis_runs.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("evidence_id", sa.String(length=255), nullable=True),
            sa.Column("rating", sa.String(length=16), nullable=False),
            sa.Column("reason_tag", sa.String(length=64), nullable=True),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("created_by", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_synthesis_feedback_run_id", "synthesis_feedback", ["run_id"])
        op.create_index("ix_synthesis_feedback_evidence_id", "synthesis_feedback", ["evidence_id"])
        op.create_index("ix_synthesis_feedback_created_by", "synthesis_feedback", ["created_by"])

    if "scenario_snapshots" not in tables:
        op.create_table(
            "scenario_snapshots",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("parameters_json", sa.JSON(), nullable=False),
            sa.Column("metrics_json", sa.JSON(), nullable=False),
            sa.Column("narrative_report", sa.Text(), nullable=True),
            sa.Column("created_by", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    for table_name in (
        "scenario_snapshots",
        "synthesis_feedback",
        "synthesis_runs",
        "uploaded_data_records",
        "uploaded_data_sources",
    ):
        if table_name in tables:
            op.drop_table(table_name)
