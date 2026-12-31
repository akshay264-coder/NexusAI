"""Add multi-tenant company workspaces, typed dataset tables, PDF suggestions, and company_id scoping.

Revision ID: 006_company_workspaces
Revises: 005_admin_governance_audit
Create Date: 2026-12-31
"""
from alembic import op
import sqlalchemy as sa

revision = "006_company_workspaces"
down_revision = "005_admin_governance_audit"
branch_labels = None
depends_on = None


def _add_col_if_missing(inspector, table: str, col: sa.Column, create_idx: bool = False) -> None:
    if table not in inspector.get_table_names():
        return
    cols = {c["name"] for c in inspector.get_columns(table)}
    if col.name not in cols:
        op.add_column(table, col)
        if create_idx:
            op.create_index(f"ix_{table}_{col.name}", table, [col.name])


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "companies" not in tables:
        op.create_table(
            "companies",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("slug", sa.String(length=120), nullable=False, unique=True),
            sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("default_currency", sa.String(length=8), nullable=False, server_default="USD"),
            sa.Column("cloud_ai_consent", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("cloud_ai_consent_by", sa.String(length=255), nullable=True),
            sa.Column("cloud_ai_consent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by", sa.String(length=255), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_companies_slug", "companies", ["slug"], unique=True)

    if "company_memberships" not in tables:
        op.create_table(
            "company_memberships",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("role", sa.String(length=32), nullable=False, server_default="VIEWER"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("company_id", "user_id", name="uq_company_membership"),
        )
        op.create_index("ix_company_memberships_company_id", "company_memberships", ["company_id"])
        op.create_index("ix_company_memberships_user_id", "company_memberships", ["user_id"])

    if "company_suppliers" not in tables:
        op.create_table(
            "company_suppliers",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("supplier_id", sa.String(length=100), nullable=False),
            sa.Column("name", sa.String(length=255), nullable=False),
            sa.Column("country", sa.String(length=120), nullable=True),
            sa.Column("category", sa.String(length=120), nullable=True),
            sa.Column("tier", sa.Integer(), nullable=True),
            sa.Column("lead_time_days", sa.Integer(), nullable=True),
            sa.Column("single_source", sa.Boolean(), nullable=True),
            sa.Column("financial_rating", sa.String(length=32), nullable=True),
            sa.Column("reliability_score", sa.Float(), nullable=True),
            sa.Column("annual_spend", sa.Float(), nullable=True),
            sa.Column("currency", sa.String(length=16), nullable=True),
            sa.Column("source_id", sa.String(length=36), sa.ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source_filename", sa.String(length=255), nullable=True),
            sa.Column("source_row", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("company_id", "supplier_id", name="uq_company_supplier_id"),
        )
        op.create_index("ix_company_suppliers_company_id", "company_suppliers", ["company_id"])
        op.create_index("ix_company_suppliers_supplier_id", "company_suppliers", ["supplier_id"])
        op.create_index("ix_company_suppliers_source_id", "company_suppliers", ["source_id"])

    if "company_inventory" not in tables:
        op.create_table(
            "company_inventory",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("part_id", sa.String(length=100), nullable=False),
            sa.Column("part_name", sa.String(length=255), nullable=False),
            sa.Column("supplier_id", sa.String(length=100), nullable=True),
            sa.Column("current_stock_units", sa.Float(), nullable=True),
            sa.Column("safety_stock_units", sa.Float(), nullable=True),
            sa.Column("daily_consumption_units", sa.Float(), nullable=True),
            sa.Column("reorder_lead_time_days", sa.Integer(), nullable=True),
            sa.Column("unit_cost", sa.Float(), nullable=True),
            sa.Column("finished_product", sa.String(length=255), nullable=True),
            sa.Column("daily_revenue_impact", sa.Float(), nullable=True),
            sa.Column("currency", sa.String(length=16), nullable=True),
            sa.Column("unit_of_measure", sa.String(length=32), nullable=True),
            sa.Column("source_id", sa.String(length=36), sa.ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source_filename", sa.String(length=255), nullable=True),
            sa.Column("source_row", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("company_id", "part_id", name="uq_company_inventory_part_id"),
        )
        op.create_index("ix_company_inventory_company_id", "company_inventory", ["company_id"])
        op.create_index("ix_company_inventory_part_id", "company_inventory", ["part_id"])
        op.create_index("ix_company_inventory_source_id", "company_inventory", ["source_id"])

    if "company_financials" not in tables:
        op.create_table(
            "company_financials",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("entity_name", sa.String(length=255), nullable=True),
            sa.Column("period", sa.String(length=64), nullable=False),
            sa.Column("period_start", sa.String(length=32), nullable=True),
            sa.Column("period_end", sa.String(length=32), nullable=True),
            sa.Column("days_in_period", sa.Integer(), nullable=True),
            sa.Column("currency", sa.String(length=16), nullable=True),
            sa.Column("revenue", sa.Float(), nullable=True),
            sa.Column("cogs", sa.Float(), nullable=True),
            sa.Column("gross_profit", sa.Float(), nullable=True),
            sa.Column("operating_expenses", sa.Float(), nullable=True),
            sa.Column("operating_income", sa.Float(), nullable=True),
            sa.Column("net_income", sa.Float(), nullable=True),
            sa.Column("cash_and_equivalents", sa.Float(), nullable=True),
            sa.Column("marketable_securities", sa.Float(), nullable=True),
            sa.Column("accounts_receivable", sa.Float(), nullable=True),
            sa.Column("inventory", sa.Float(), nullable=True),
            sa.Column("current_assets", sa.Float(), nullable=True),
            sa.Column("total_assets", sa.Float(), nullable=True),
            sa.Column("accounts_payable", sa.Float(), nullable=True),
            sa.Column("short_term_debt", sa.Float(), nullable=True),
            sa.Column("current_liabilities", sa.Float(), nullable=True),
            sa.Column("long_term_debt", sa.Float(), nullable=True),
            sa.Column("total_debt", sa.Float(), nullable=True),
            sa.Column("total_liabilities", sa.Float(), nullable=True),
            sa.Column("total_equity", sa.Float(), nullable=True),
            sa.Column("retained_earnings", sa.Float(), nullable=True),
            sa.Column("operating_cash_flow", sa.Float(), nullable=True),
            sa.Column("market_value_equity", sa.Float(), nullable=True),
            sa.Column("source_id", sa.String(length=36), sa.ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source_filename", sa.String(length=255), nullable=True),
            sa.Column("source_row", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("company_id", "period", name="uq_company_financial_period"),
        )
        op.create_index("ix_company_financials_company_id", "company_financials", ["company_id"])
        op.create_index("ix_company_financials_period", "company_financials", ["period"])
        op.create_index("ix_company_financials_source_id", "company_financials", ["source_id"])

    if "company_supply_links" not in tables:
        op.create_table(
            "company_supply_links",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("supplier_id", sa.String(length=100), nullable=False),
            sa.Column("part_id", sa.String(length=100), nullable=False),
            sa.Column("product_name", sa.String(length=255), nullable=False),
            sa.Column("daily_revenue_impact", sa.Float(), nullable=True),
            sa.Column("allocation_pct", sa.Float(), nullable=True),
            sa.Column("lead_time_days", sa.Integer(), nullable=True),
            sa.Column("currency", sa.String(length=16), nullable=True),
            sa.Column("source_id", sa.String(length=36), sa.ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), nullable=True),
            sa.Column("source_filename", sa.String(length=255), nullable=True),
            sa.Column("source_row", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("company_id", "supplier_id", "part_id", "product_name", name="uq_company_supply_link"),
        )
        op.create_index("ix_company_supply_links_company_id", "company_supply_links", ["company_id"])
        op.create_index("ix_company_supply_links_supplier_id", "company_supply_links", ["supplier_id"])
        op.create_index("ix_company_supply_links_part_id", "company_supply_links", ["part_id"])
        op.create_index("ix_company_supply_links_source_id", "company_supply_links", ["source_id"])

    if "pdf_extracted_suggestions" not in tables:
        op.create_table(
            "pdf_extracted_suggestions",
            sa.Column("id", sa.String(length=36), primary_key=True),
            sa.Column("company_id", sa.String(length=36), sa.ForeignKey("companies.id", ondelete="CASCADE"), nullable=False),
            sa.Column("source_id", sa.String(length=36), sa.ForeignKey("uploaded_data_sources.id", ondelete="CASCADE"), nullable=False),
            sa.Column("filename", sa.String(length=255), nullable=False),
            sa.Column("page_ref", sa.String(length=64), nullable=False),
            sa.Column("target_dataset", sa.String(length=32), nullable=False),
            sa.Column("field_name", sa.String(length=64), nullable=False),
            sa.Column("suggested_value", sa.Text(), nullable=False),
            sa.Column("excerpt", sa.Text(), nullable=True),
            sa.Column("currency", sa.String(length=16), nullable=True),
            sa.Column("period", sa.String(length=64), nullable=True),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("reviewed_by", sa.String(length=255), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_pdf_extracted_suggestions_company_id", "pdf_extracted_suggestions", ["company_id"])
        op.create_index("ix_pdf_extracted_suggestions_source_id", "pdf_extracted_suggestions", ["source_id"])

    # Add nullable company_id & dataset columns to existing tables
    for tbl in ("investigations", "documents", "uploaded_data_sources", "synthesis_runs", "scenario_snapshots", "audit_logs"):
        _add_col_if_missing(inspector, tbl, sa.Column("company_id", sa.String(length=36), nullable=True), create_idx=True)

    _add_col_if_missing(inspector, "uploaded_data_sources", sa.Column("dataset_type", sa.String(length=32), nullable=True))
    _add_col_if_missing(inspector, "uploaded_data_sources", sa.Column("validation_summary", sa.JSON(), nullable=True))


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    for tbl in (
        "pdf_extracted_suggestions",
        "company_supply_links",
        "company_financials",
        "company_inventory",
        "company_suppliers",
        "company_memberships",
        "companies",
    ):
        if tbl in tables:
            op.drop_table(tbl)

    for tbl, cols in (
        ("audit_logs", ["company_id"]),
        ("scenario_snapshots", ["company_id"]),
        ("synthesis_runs", ["company_id"]),
        ("uploaded_data_sources", ["validation_summary", "dataset_type", "company_id"]),
        ("documents", ["company_id"]),
        ("investigations", ["company_id"]),
    ):
        if tbl in tables:
            existing = {c["name"] for c in inspector.get_columns(tbl)}
            existing_idxs = {idx["name"] for idx in inspector.get_indexes(tbl)}
            for cname in cols:
                if cname in existing:
                    with op.batch_alter_table(tbl) as batch:
                        idx_name = f"ix_{tbl}_{cname}"
                        if idx_name in existing_idxs:
                            batch.drop_index(idx_name)
                        batch.drop_column(cname)
