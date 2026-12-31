"""Unit & integration tests for the plain-English executive Summary engine and 1-page PDF export."""

import io
import uuid
from fastapi.testclient import TestClient
from pypdf import PdfReader

from backend.app.analytics.summary import build_executive_summary
from backend.app.core.database import SessionLocal, init_db
from backend.app.main import app
from backend.app.models.investigation import User
from backend.app.schemas.analytics import InventoryRecord, SupplierRecord
from backend.app.security.auth import hash_password


def _login_user(client: TestClient, email: str, name: str, password: str = "StrongPass123!") -> str:
    init_db()
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        if not u:
            u = User(
                id=str(uuid.uuid4()),
                email=email,
                full_name=name,
                hashed_password=hash_password(password),
                role="ANALYST",
                is_active=True,
            )
            db.add(u)
            db.commit()
    res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_summary_period_comparison_and_causal_honesty():
    """Verify profit drop calculation vs previous period NEVER blames a supplier without proof."""
    periods = [
        {
            "entity_name": "TestCo",
            "period": "2025-Q1",
            "days_in_period": 90,
            "currency": "USD",
            "source_filename": "fin_q1.csv",
            "source_row": "row:1",
            "revenue": 1_000_000.0,
            "cogs": 600_000.0,
            "operating_expenses": 200_000.0,
            "net_income": 200_000.0,
            "cash_and_equivalents": 400_000.0,
            "total_debt": 300_000.0,
            "current_assets": 600_000.0,
            "current_liabilities": 300_000.0,
        },
        {
            "entity_name": "TestCo",
            "period": "2025-Q2",
            "days_in_period": 90,
            "currency": "USD",
            "source_filename": "fin_q2.csv",
            "source_row": "row:1",
            "revenue": 900_000.0,
            "cogs": 650_000.0,
            "operating_expenses": 300_000.0,
            "net_income": -50_000.0,  # Profit -> Loss swing!
            "cash_and_equivalents": 250_000.0,
            "total_debt": 350_000.0,
            "current_assets": 450_000.0,
            "current_liabilities": 300_000.0,
        },
    ]
    suppliers = [
        SupplierRecord(
            supplier_id="S-1",
            name="Acme Parts",
            tier=1,
            country="Germany",
            category="Hardware",
            lead_time_days=40,
            single_source=True,
            financial_rating="A",
            reliability_score=0.9,
            annual_spend_usd=500_000.0,
        )
    ]
    inventory = [
        InventoryRecord(
            part_id="P-1",
            part_name="Motor",
            supplier_id="S-1",
            safety_stock_units=50,
            current_stock_units=100,
            daily_consumption_units=10,
            reorder_lead_time_days=25,
            unit_cost_usd=100,
            finished_product="Pump",
            daily_revenue_impact_usd=20_000.0,
        )
    ]

    res = build_executive_summary(
        company_id="co-test",
        company_name="TestCo",
        is_demo=False,
        default_currency="USD",
        financial_periods=periods,
        suppliers=suppliers,
        inventory=inventory,
        selected_period="2025-Q2",
        disruption_days=25,
    )

    # Actual results vs previous period
    actual = res["actual_results"]
    assert actual["revenue"]["value"] == 900_000.0
    assert actual["revenue"]["abs_delta"] == -100_000.0
    assert actual["revenue"]["pct_delta"] == -10.0
    assert actual["profit_or_loss"]["value"] == -50_000.0
    assert actual["profit_or_loss"]["abs_delta"] == -250_000.0
    assert actual["profit_or_loss"]["pct_delta"] == -125.0
    assert actual["cash"]["value"] == 250_000.0
    assert actual["debt"]["value"] == 350_000.0
    assert actual["current_ratio"]["value"] == 1.5
    assert actual["revenue"]["source_file"] == "fin_q2.csv"
    assert actual["revenue"]["formula"]
    assert actual["revenue"]["currency"] == "USD"
    assert actual["revenue"]["period"] == "2025-Q2"

    # Separate estimated loss (100/10 = 10d buffer; 25d halt => 15d * 20k = 300k)
    est = res["estimated_loss"]
    assert est["is_estimate"] is True
    assert est["status"] == "calculated"
    assert est["buffer_days"] == 10.0
    assert est["net_downtime_days"] == 15.0
    assert est["estimated_revenue_at_risk"] == 300_000.0
    assert est["formula"]

    # Strict causal honesty: MUST NOT claim Acme Parts caused Q2 loss!
    assert res["cause_verified"] is False
    assert "cannot prove" in res["answers"]["why"].lower()
    assert "not the cause" in res["answers"]["why"].lower()

    # Risk path has 5 linear plain-English hops
    assert len(res["risk_path"]) == 5
    assert res["risk_path"][0]["entity"] == "Acme Parts"
    assert "300" in res["risk_path"][-1]["entity"]


def test_summary_missing_data_never_invents_zero():
    """Verify missing debt/cash/previous period/suppliers return cannot_calculate with missing field names."""
    res = build_executive_summary(
        company_id="co-sparse",
        company_name="SparseCo",
        is_demo=False,
        default_currency="EUR",
        financial_periods=[
            {
                "entity_name": "SparseCo",
                "period": "2025-Q1",
                "currency": "EUR",
                "source_filename": "sparse.csv",
                "source_row": "row:1",
                "revenue": 500_000.0,
                "net_income": None,
                "cash_and_equivalents": None,
                "total_debt": None,
                "short_term_debt": 50_000.0,  # long_term_debt missing => cannot sum!
                "long_term_debt": None,
                "current_assets": None,
                "current_liabilities": None,
            }
        ],
        suppliers=[],
        inventory=[],
    )

    assert res["previous_period"] is None
    assert res["actual_results"]["revenue"]["status"] == "calculated"
    assert res["actual_results"]["profit_or_loss"]["status"] == "cannot_calculate"
    assert "net_income" in res["actual_results"]["profit_or_loss"]["missing_fields"]
    assert res["actual_results"]["debt"]["status"] == "cannot_calculate"
    assert "long_term_debt" in res["actual_results"]["debt"]["missing_fields"]
    assert res["estimated_loss"]["status"] == "cannot_calculate"
    assert len(res["missing_data"]) >= 3
    assert "Apex" not in res["company_name"]


def test_summary_api_and_one_page_pdf_export():
    """Verify /analytics/summary and /reports/summary-pdf (strictly 1 A4 page) for a real company."""
    client = TestClient(app)
    sfx = uuid.uuid4().hex[:6]
    tok = _login_user(client, f"mgr.{sfx}@summaryco.test", "Manager Summary")
    hdr = {"Authorization": f"Bearer {tok}"}

    co = client.post(
        "/api/v1/companies",
        json={"name": f"SummaryCo {sfx}", "default_currency": "GBP"},
        headers=hdr,
    )
    assert co.status_code == 201
    cid = co.json()["id"]
    hdr_co = {**hdr, "X-Company-Id": cid}

    # Upload 2 quarters of real CSV financials
    fin_csv = (
        "period,period_start,period_end,days_in_period,currency,revenue,cogs,operating_expenses,net_income,cash_and_equivalents,total_debt,current_assets,current_liabilities\n"
        "2025-Q1,2025-01-01,2025-03-31,90,GBP,2000000,1200000,400000,300000,500000,600000,1100000,500000\n"
        "2025-Q2,2025-04-01,2025-06-30,90,GBP,1800000,1250000,420000,110000,420000,650000,980000,520000\n"
    ).encode("utf-8")
    assert client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("summaryco_fin.csv", fin_csv, "text/csv")},
        data={"dataset_type": "financials"},
        headers=hdr_co,
    ).status_code == 200

    # Summary endpoint compares Q2 vs Q1 in GBP
    s_res = client.get("/api/v1/analytics/summary?period=2025-Q2&disruption_days=30", headers=hdr_co)
    assert s_res.status_code == 200, s_res.text
    s_data = s_res.json()
    assert s_data["currency"] == "GBP"
    assert s_data["selected_period"] == "2025-Q2"
    assert s_data["previous_period"] == "2025-Q1"
    assert s_data["actual_results"]["revenue"]["abs_delta"] == -200_000.0
    assert s_data["actual_results"]["revenue"]["source_file"] == "summaryco_fin.csv"
    assert s_data["cause_verified"] is False
    assert len(s_data["trend"]) == 2

    # One-page PDF export must be valid PDF and EXACTLY 1 page
    pdf_res = client.get("/api/v1/reports/summary-pdf?period=2025-Q2&disruption_days=30", headers=hdr_co)
    assert pdf_res.status_code == 200, pdf_res.text
    assert pdf_res.headers["content-type"].startswith("application/pdf")
    assert pdf_res.content.startswith(b"%PDF-")
    reader = PdfReader(io.BytesIO(pdf_res.content))
    assert len(reader.pages) == 1
    page_text = reader.pages[0].extract_text() or ""
    assert "ESTIMATED LOSS" in page_text
    assert "summaryco_fin.csv" in page_text
