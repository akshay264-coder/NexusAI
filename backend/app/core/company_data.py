"""Typed data loaders for real company workspaces (strictly zero demo/Apex fallback)."""

from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from backend.app.models.investigation import (
    Company,
    CompanyFinancial,
    CompanyInventory,
    CompanySupplier,
    CompanySupplyLink,
)
from backend.app.schemas.analytics import (
    FinancialStatementInput,
    InventoryRecord,
    SupplierRecord,
)


def load_company_financial_data(
    db: Session,
    company: Company,
) -> Tuple[Optional[FinancialStatementInput], List[Dict[str, str]], Optional[str], List[str]]:
    """Return latest uploaded financial statement for a real company, with provenance & missing notes."""
    row = (
        db.query(CompanyFinancial)
        .filter(CompanyFinancial.company_id == company.id)
        .order_by(CompanyFinancial.period.desc(), CompanyFinancial.created_at.desc())
        .first()
    )
    if not row:
        return (
            None,
            [],
            company.default_currency,
            ["financials dataset (upload a financials CSV/XLSX or confirm extracted PDF values)"],
        )

    src_entry = [
        {
            "filename": row.source_filename or "uploaded_financials",
            "page_or_row": row.source_row or row.period,
            "field": "financials",
        }
    ]
    stmt = FinancialStatementInput(
        entity_name=row.entity_name or company.name,
        period=row.period,
        days_in_period=row.days_in_period or 90,
        revenue=row.revenue,
        cogs=row.cogs,
        gross_profit=row.gross_profit,
        operating_expenses=row.operating_expenses,
        operating_income=row.operating_income,
        net_income=row.net_income,
        cash_and_equivalents=row.cash_and_equivalents,
        marketable_securities=row.marketable_securities,
        accounts_receivable=row.accounts_receivable,
        inventory=row.inventory,
        current_assets=row.current_assets,
        total_assets=row.total_assets,
        accounts_payable=row.accounts_payable,
        short_term_debt=row.short_term_debt,
        current_liabilities=row.current_liabilities,
        long_term_debt=row.long_term_debt,
        total_debt=row.total_debt,
        total_liabilities=row.total_liabilities,
        total_equity=row.total_equity,
        retained_earnings=row.retained_earnings,
        operating_cash_flow=row.operating_cash_flow,
        market_value_equity=row.market_value_equity,
    )
    missing: List[str] = []
    if row.days_in_period is None:
        missing.append("days_in_period (defaulting only for period label; specify exact days for DSO/DIO/DPO)")
    return stmt, src_entry, row.currency or company.default_currency, missing


def load_company_suppliers_data(
    db: Session,
    company: Company,
) -> Tuple[List[SupplierRecord], List[Dict[str, str]], Optional[str], List[str]]:
    """Return validated SupplierRecord rows strictly for this company (skipping rows missing required calc fields)."""
    rows = (
        db.query(CompanySupplier)
        .filter(CompanySupplier.company_id == company.id)
        .order_by(CompanySupplier.supplier_id.asc())
        .all()
    )
    if not rows:
        return [], [], company.default_currency, ["suppliers dataset (upload a suppliers CSV/XLSX)"]

    records: List[SupplierRecord] = []
    sources: List[Dict[str, str]] = []
    missing_notes: List[str] = []
    currency: Optional[str] = None

    for r in rows:
        if r.currency and not currency:
            currency = r.currency
        row_missing: List[str] = []
        if r.annual_spend is None:
            row_missing.append("annual_spend")
        if r.lead_time_days is None:
            row_missing.append("lead_time_days")
        if r.reliability_score is None:
            row_missing.append("reliability_score")
        if r.single_source is None:
            row_missing.append("single_source")
        if row_missing:
            missing_notes.append(
                f"Supplier {r.supplier_id} ({r.source_filename or 'upload'} {r.source_row or ''}): missing {', '.join(row_missing)}"
            )
            continue

        records.append(
            SupplierRecord(
                supplier_id=r.supplier_id,
                name=r.name,
                tier=r.tier if r.tier is not None else 1,
                country=r.country or "Not specified",
                category=r.category or "General",
                lead_time_days=int(r.lead_time_days),
                single_source=bool(r.single_source),
                financial_rating=r.financial_rating or "Not rated",
                reliability_score=float(r.reliability_score),
                annual_spend_usd=float(r.annual_spend),
                criticality="MEDIUM",
            )
        )
        sources.append(
            {
                "filename": r.source_filename or "uploaded_suppliers",
                "page_or_row": r.source_row or r.supplier_id,
                "field": r.supplier_id,
            }
        )

    return records, sources, currency or company.default_currency, missing_notes


def load_company_links_data(db: Session, company: Company) -> List[CompanySupplyLink]:
    return (
        db.query(CompanySupplyLink)
        .filter(CompanySupplyLink.company_id == company.id)
        .order_by(CompanySupplyLink.supplier_id.asc(), CompanySupplyLink.part_id.asc())
        .all()
    )


def load_company_inventory_data(
    db: Session,
    company: Company,
) -> Tuple[List[InventoryRecord], List[Dict[str, str]], Optional[str], List[str]]:
    """Return validated InventoryRecord rows merged with explicit supply links strictly for this company."""
    rows = (
        db.query(CompanyInventory)
        .filter(CompanyInventory.company_id == company.id)
        .order_by(CompanyInventory.part_id.asc())
        .all()
    )
    if not rows:
        return [], [], company.default_currency, ["inventory dataset (upload an inventory CSV/XLSX)"]

    links = load_company_links_data(db, company)
    link_by_part: Dict[str, CompanySupplyLink] = {}
    for lk in links:
        link_by_part.setdefault(lk.part_id, lk)

    records: List[InventoryRecord] = []
    sources: List[Dict[str, str]] = []
    missing_notes: List[str] = []
    currency: Optional[str] = None

    for r in rows:
        if r.currency and not currency:
            currency = r.currency
        lk = link_by_part.get(r.part_id)

        supp_id = r.supplier_id or (lk.supplier_id if lk else None)
        prod_name = r.finished_product or (lk.product_name if lk else None)
        daily_rev = r.daily_revenue_impact if r.daily_revenue_impact is not None else (lk.daily_revenue_impact if lk else None)
        lead_time = r.reorder_lead_time_days if r.reorder_lead_time_days is not None else (lk.lead_time_days if lk else None)

        row_missing: List[str] = []
        if r.current_stock_units is None:
            row_missing.append("current_stock_units")
        if r.safety_stock_units is None:
            row_missing.append("safety_stock_units")
        if r.daily_consumption_units is None:
            row_missing.append("daily_consumption_units")
        if lead_time is None:
            row_missing.append("reorder_lead_time_days")
        if r.unit_cost is None:
            row_missing.append("unit_cost")
        if daily_rev is None:
            row_missing.append("daily_revenue_impact")
        if not supp_id:
            row_missing.append("supplier_id")
        if not prod_name:
            row_missing.append("finished_product")

        if row_missing:
            missing_notes.append(
                f"Part {r.part_id} ({r.source_filename or 'upload'} {r.source_row or ''}): missing {', '.join(row_missing)}"
            )
            continue

        records.append(
            InventoryRecord(
                part_id=r.part_id,
                part_name=r.part_name,
                supplier_id=supp_id,
                safety_stock_units=float(r.safety_stock_units),
                current_stock_units=float(r.current_stock_units),
                daily_consumption_units=float(r.daily_consumption_units),
                reorder_lead_time_days=int(lead_time),
                unit_cost_usd=float(r.unit_cost),
                finished_product=prod_name,
                daily_revenue_impact_usd=float(daily_rev),
            )
        )
        sources.append(
            {
                "filename": r.source_filename or "uploaded_inventory",
                "page_or_row": r.source_row or r.part_id,
                "field": r.part_id,
            }
        )

    return records, sources, currency or company.default_currency, missing_notes


def load_all_company_financial_periods(
    db: Session,
    company: Company,
) -> List[Dict[str, Any]]:
    """Return ALL uploaded financial periods for a real company, sorted chronologically, with provenance."""
    rows = (
        db.query(CompanyFinancial)
        .filter(CompanyFinancial.company_id == company.id)
        .order_by(CompanyFinancial.period.asc(), CompanyFinancial.created_at.asc())
        .all()
    )
    out: List[Dict[str, Any]] = []
    for row in rows:
        out.append(
            {
                "entity_name": row.entity_name or company.name,
                "period": row.period,
                "period_start": row.period_start,
                "period_end": row.period_end,
                "days_in_period": row.days_in_period,
                "currency": row.currency or company.default_currency,
                "source_filename": row.source_filename or "uploaded_financials",
                "source_row": row.source_row or row.period,
                "revenue": row.revenue,
                "cogs": row.cogs,
                "gross_profit": row.gross_profit,
                "operating_expenses": row.operating_expenses,
                "operating_income": row.operating_income,
                "net_income": row.net_income,
                "cash_and_equivalents": row.cash_and_equivalents,
                "marketable_securities": row.marketable_securities,
                "accounts_receivable": row.accounts_receivable,
                "inventory": row.inventory,
                "current_assets": row.current_assets,
                "total_assets": row.total_assets,
                "accounts_payable": row.accounts_payable,
                "short_term_debt": row.short_term_debt,
                "current_liabilities": row.current_liabilities,
                "long_term_debt": row.long_term_debt,
                "total_debt": row.total_debt,
                "total_liabilities": row.total_liabilities,
                "total_equity": row.total_equity,
                "retained_earnings": row.retained_earnings,
                "operating_cash_flow": row.operating_cash_flow,
                "market_value_equity": row.market_value_equity,
            }
        )
    return out


def load_company_raw_rows_summary(db: Session, company: Company) -> Dict[str, Any]:
    """Return raw company records for transparency & empty-state diagnostics."""
    return {
        "financials": db.query(CompanyFinancial).filter(CompanyFinancial.company_id == company.id).count(),
        "suppliers": db.query(CompanySupplier).filter(CompanySupplier.company_id == company.id).count(),
        "inventory": db.query(CompanyInventory).filter(CompanyInventory.company_id == company.id).count(),
        "links": db.query(CompanySupplyLink).filter(CompanySupplyLink.company_id == company.id).count(),
    }
