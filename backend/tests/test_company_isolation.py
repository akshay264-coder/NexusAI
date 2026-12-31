"""End-to-end two-company isolation, CSV/XLSX validation, strict cannot-calculate, PDF review, and cloud consent tests."""

import io
import uuid
import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.database import SessionLocal, init_db
from backend.app.models.investigation import Company, CompanyMembership, PdfExtractedSuggestion, User
from backend.app.security.auth import hash_password


def _register_and_login(client: TestClient, email: str, name: str, password: str = "StrongPass123!") -> str:
    # Ensure user exists via DB so we don't depend on bootstrap-first-user ordering across tests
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


def _auth_hdr(token: str, company_id: str | None = None) -> dict:
    h = {"Authorization": f"Bearer {token}"}
    if company_id:
        h["X-Company-Id"] = company_id
    return h


def _make_simple_pdf(text_line: str) -> bytes:
    """Build a minimal valid single-page PDF containing extractable text."""
    esc = text_line.replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({esc}) Tj ET".encode("latin-1")
    objs = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /Resources << /Font << /F1 4 0 R >> >> /MediaBox [0 0 612 792] /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1") + stream + b"\nendstream\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n".encode("latin-1"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


def test_two_company_isolation_validation_and_provenance():
    client = TestClient(app)
    suffix = uuid.uuid4().hex[:6]

    tok_a = _register_and_login(client, f"alice.{suffix}@northstar.test", "Alice Northstar")
    tok_b = _register_and_login(client, f"bob.{suffix}@harborline.test", "Bob Harborline")

    # 1. Create two separate real company workspaces
    ca = client.post(
        "/api/v1/companies",
        json={"name": f"Northstar Robotics {suffix}", "default_currency": "USD"},
        headers=_auth_hdr(tok_a),
    )
    assert ca.status_code == 201, ca.text
    company_a = ca.json()["id"]

    cb = client.post(
        "/api/v1/companies",
        json={"name": f"Harborline Foods {suffix}", "default_currency": "EUR"},
        headers=_auth_hdr(tok_b),
    )
    assert cb.status_code == 201, cb.text
    company_b = cb.json()["id"]

    # 2. Empty real workspace NEVER falls back to Apex or SUP-001
    empty_fin = client.post("/api/v1/analytics/financial", headers=_auth_hdr(tok_a, company_a))
    assert empty_fin.status_code == 200
    ef = empty_fin.json()
    assert ef["is_demo"] is False
    assert ef["data_status"] == "missing_data"
    assert ef["composite_financial_risk_score"] is None
    assert ef["risk_level"] == "CANNOT_CALCULATE"
    assert ef["liquidity"]["current_ratio"]["status"] == "cannot_calculate"
    assert "current_assets" in ef["liquidity"]["current_ratio"]["missing_fields"]
    assert "Apex" not in ef["entity_name"]

    empty_scen = client.post(
        "/api/v1/scenarios/run",
        json={"scenario_name": "Missing Test", "disruption_duration_days": 30},
        headers=_auth_hdr(tok_a, company_a),
    )
    assert empty_scen.status_code == 200
    assert empty_scen.json()["status"] == "cannot_calculate"
    assert "affected_supplier_id" in empty_scen.json()["missing_fields"]

    # 3. Templates download cleanly for both CSV and XLSX
    for dtype in ("suppliers", "inventory", "financials", "links"):
        t_csv = client.get(f"/api/v1/data-sources/templates/{dtype}?format=csv")
        assert t_csv.status_code == 200 and len(t_csv.content) > 20
        t_xlsx = client.get(f"/api/v1/data-sources/templates/{dtype}?format=xlsx")
        assert t_xlsx.status_code == 200 and t_xlsx.content.startswith(b"PK")

    # 4. Validation blocks mixed currencies, invalid numbers, bad dates, and duplicate keys
    bad_mixed_curr = (
        "supplier_id,name,country,annual_spend,currency,lead_time_days,single_source,reliability_score\n"
        "NR-1,Alpha,Germany,100000,USD,20,true,0.9\n"
        "NR-2,Beta,France,200000,EUR,15,false,0.95\n"
    ).encode("utf-8")
    r_bad = client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("mixed.csv", bad_mixed_curr, "text/csv")},
        data={"dataset_type": "suppliers"},
        headers=_auth_hdr(tok_a, company_a),
    )
    assert r_bad.status_code == 422
    codes = {e["code"] for e in r_bad.json()["detail"]["validation"]["errors"]}
    assert "MIXED_CURRENCIES" in codes

    bad_fin = (
        "period,period_start,period_end,currency,revenue\n"
        "2025-Q1,2025-03-31,2025-01-01,USD,not_a_number\n"
        "2025-Q1,2025-01-01,2025-03-31,USD,500000\n"
    ).encode("utf-8")
    r_bad_fin = client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("bad_fin.csv", bad_fin, "text/csv")},
        data={"dataset_type": "financials"},
        headers=_auth_hdr(tok_a, company_a),
    )
    assert r_bad_fin.status_code == 422
    fin_codes = {e["code"] for e in r_bad_fin.json()["detail"]["validation"]["errors"]}
    assert "INVALID_NUMBER" in fin_codes
    assert "INVALID_DATE_RANGE" in fin_codes
    assert "DUPLICATE_ROW" in fin_codes

    # 5. Upload Company A (Northstar Robotics — USD) typed datasets including links
    nr_sup = (
        "supplier_id,name,country,category,tier,lead_time_days,single_source,financial_rating,reliability_score,annual_spend,currency\n"
        "NR-SUP-1,Nordic Actuator GmbH,Germany,Motion,1,40,true,A,0.88,4000000,USD\n"
        "NR-SUP-2,Baltic Steel AB,Sweden,Metal,2,18,false,AA,0.97,1000000,USD\n"
    ).encode("utf-8")
    assert client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("nr_suppliers.csv", nr_sup, "text/csv")},
        data={"dataset_type": "suppliers"},
        headers=_auth_hdr(tok_a, company_a),
    ).status_code == 200

    nr_inv = (
        "part_id,part_name,current_stock_units,safety_stock_units,daily_consumption_units,reorder_lead_time_days,unit_cost,currency,unit_of_measure\n"
        "NR-PART-1,Servo Actuator,100,80,10,25,300,USD,units\n"
    ).encode("utf-8")
    assert client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("nr_inventory.csv", nr_inv, "text/csv")},
        data={"dataset_type": "inventory"},
        headers=_auth_hdr(tok_a, company_a),
    ).status_code == 200

    nr_links = (
        "supplier_id,part_id,product_name,daily_revenue_impact,allocation_pct,lead_time_days,currency\n"
        "NR-SUP-1,NR-PART-1,Northstar Arm X1,50000,100,40,USD\n"
    ).encode("utf-8")
    assert client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("nr_links.csv", nr_links, "text/csv")},
        data={"dataset_type": "links"},
        headers=_auth_hdr(tok_a, company_a),
    ).status_code == 200

    # Financials intentionally omits inventory & retained_earnings to verify strict cannot_calculate
    nr_fin = (
        "period,period_start,period_end,days_in_period,currency,revenue,cogs,net_income,cash_and_equivalents,current_assets,current_liabilities,total_assets\n"
        "2025-Q1,2025-01-01,2025-03-31,90,USD,10000000,6000000,1500000,2500000,5000000,2000000,15000000\n"
    ).encode("utf-8")
    assert client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("nr_fin.csv", nr_fin, "text/csv")},
        data={"dataset_type": "financials"},
        headers=_auth_hdr(tok_a, company_a),
    ).status_code == 200

    # 6. Upload Company B (Harborline Foods — EUR) with very different numbers
    hb_sup = (
        "supplier_id,name,country,category,tier,lead_time_days,single_source,financial_rating,reliability_score,annual_spend,currency\n"
        "HB-SUP-9,Iberian Citrus Co,Spain,Produce,1,10,false,BBB,0.92,800000,EUR\n"
        "HB-SUP-10,Alpine Dairy SA,Switzerland,Dairy,1,12,false,A,0.96,800000,EUR\n"
    ).encode("utf-8")
    assert client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("hb_suppliers.csv", hb_sup, "text/csv")},
        data={"dataset_type": "suppliers"},
        headers=_auth_hdr(tok_b, company_b),
    ).status_code == 200

    hb_fin = (
        "period,period_start,period_end,days_in_period,currency,revenue,cogs,net_income,cash_and_equivalents,current_assets,inventory,current_liabilities,total_assets,total_debt,total_equity\n"
        "2025-Q1,2025-01-01,2025-03-31,90,EUR,4000000,3200000,200000,300000,1200000,400000,1000000,6000000,2000000,3000000\n"
    ).encode("utf-8")
    assert client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("hb_fin.csv", hb_fin, "text/csv")},
        data={"dataset_type": "financials"},
        headers=_auth_hdr(tok_b, company_b),
    ).status_code == 200

    # 7. Assert results differ cleanly & carry exact provenance + strict missing fields
    fin_a = client.post("/api/v1/analytics/financial", headers=_auth_hdr(tok_a, company_a)).json()
    fin_b = client.post("/api/v1/analytics/financial", headers=_auth_hdr(tok_b, company_b)).json()

    assert fin_a["liquidity"]["current_ratio"]["value"] == 2.5
    assert fin_a["liquidity"]["current_ratio"]["sources"][0]["filename"] == "nr_fin.csv"
    assert fin_a["liquidity"]["current_ratio"]["inputs_used"]["current_assets"] == 5000000.0
    assert fin_a["liquidity"]["quick_ratio"]["status"] == "cannot_calculate"
    assert "inventory" in fin_a["liquidity"]["quick_ratio"]["missing_fields"]
    assert fin_a["currency"] == "USD"

    assert fin_b["liquidity"]["current_ratio"]["value"] == 1.2
    assert fin_b["liquidity"]["quick_ratio"]["value"] == 0.8
    assert fin_b["currency"] == "EUR"
    assert fin_a["liquidity"]["current_ratio"]["value"] != fin_b["liquidity"]["current_ratio"]["value"]

    sup_a = client.post("/api/v1/analytics/suppliers", headers=_auth_hdr(tok_a, company_a)).json()
    sup_b = client.post("/api/v1/analytics/suppliers", headers=_auth_hdr(tok_b, company_b)).json()
    assert sup_a["herfindahl_hirschman_index"] == 6800.0  # 80^2 + 20^2
    assert sup_b["herfindahl_hirschman_index"] == 5000.0  # 50^2 + 50^2
    assert all(r["supplier_id"].startswith("NR-") for r in sup_a["supplier_rankings"])
    assert all(r["supplier_id"].startswith("HB-") for r in sup_b["supplier_rankings"])

    # 8. Assert graph isolation (explicit link chain exists in A, zero cross-leak, zero Apex/SUP-001)
    topo_a = client.get("/api/v1/graph/topology", headers=_auth_hdr(tok_a, company_a)).json()
    ids_a = {n["id"] for n in topo_a["nodes"]}
    assert "NR-SUP-1" in ids_a and "NR-PART-1" in ids_a and "PROD-NORTHSTAR-ARM-X1" in ids_a
    assert "COMP-APEX" not in ids_a and "SUP-001" not in ids_a and "HB-SUP-9" not in ids_a

    topo_b = client.get("/api/v1/graph/topology", headers=_auth_hdr(tok_b, company_b)).json()
    ids_b = {n["id"] for n in topo_b["nodes"]}
    assert "HB-SUP-9" in ids_b
    assert "COMP-APEX" not in ids_b and "SUP-001" not in ids_b and "NR-SUP-1" not in ids_b

    # 9. Scenario uses Company A's real link data (100 units / 10 per day = 10d buffer; 25d outage => 15d downtime)
    scen_a = client.post(
        "/api/v1/scenarios/run",
        json={"scenario_name": "Nordic Halt", "affected_supplier_id": "NR-SUP-1", "disruption_duration_days": 25},
        headers=_auth_hdr(tok_a, company_a),
    ).json()
    assert scen_a["status"] == "calculated"
    assert scen_a["available_buffer_days"] == 10.0
    assert scen_a["net_downtime_days"] == 15.0
    assert scen_a["stressed"]["revenue_loss_usd"] == 750000.0  # 15 * 50,000

    # 10. Cross-tenant RBAC: Alice CANNOT access Bob's workspace (403)
    assert client.post("/api/v1/analytics/financial", headers=_auth_hdr(tok_a, company_b)).status_code == 403
    assert client.get("/api/v1/graph/topology", headers=_auth_hdr(tok_a, company_b)).status_code == 403
    assert client.get("/api/v1/data-sources", headers=_auth_hdr(tok_a, company_b)).status_code == 403
    assert client.get("/api/v1/companies/" + company_b, headers=_auth_hdr(tok_a)).status_code == 403

    # 11. PDF values extracted strictly as pending suggestions — human confirmation required!
    pdf_bytes = _make_simple_pdf("Q1 2025 Summary: Inventory: 1000000 USD")
    r_pdf = client.post(
        "/api/v1/data-sources/ingest",
        files={"file": ("memo_q1.pdf", pdf_bytes, "application/pdf")},
        data={"dataset_type": "pdf"},
        headers=_auth_hdr(tok_a, company_a),
    )
    assert r_pdf.status_code == 200
    assert r_pdf.json()["pdf_suggestions_created"] >= 1

    # Before confirmation: quick_ratio is STILL cannot_calculate!
    fin_before = client.post("/api/v1/analytics/financial", headers=_auth_hdr(tok_a, company_a)).json()
    assert fin_before["liquidity"]["quick_ratio"]["status"] == "cannot_calculate"

    sugs = client.get("/api/v1/data-sources/suggestions?status=pending", headers=_auth_hdr(tok_a, company_a)).json()
    inv_sug = next(s for s in sugs if s["field_name"] == "inventory")
    r_conf = client.post(
        f"/api/v1/data-sources/suggestions/{inv_sug['id']}/confirm",
        json={"value": "1000000", "period": "2025-Q1", "currency": "USD"},
        headers=_auth_hdr(tok_a, company_a),
    )
    assert r_conf.status_code == 200
    # After confirmation: quick_ratio calculates immediately = (5M - 1M) / 2M = 2.0!
    fin_after = client.post("/api/v1/analytics/financial", headers=_auth_hdr(tok_a, company_a)).json()
    assert fin_after["liquidity"]["quick_ratio"]["status"] == "calculated"
    assert fin_after["liquidity"]["quick_ratio"]["value"] == 2.0

    # 12. Local-first cloud AI consent gate: blocked with 409 without approval
    r_cloud_blocked = client.post(
        "/api/v1/llm/stream",
        json={"prompt": "Summarize risk", "mode": "cloud", "cloud_provider": "gemini"},
        headers=_auth_hdr(tok_a, company_a),
    )
    assert r_cloud_blocked.status_code == 409
    assert r_cloud_blocked.json()["detail"]["code"] == "CLOUD_CONSENT_REQUIRED"

    # Once company ADMIN approves consent, cloud consent is recorded
    r_grant = client.post(
        f"/api/v1/companies/{company_a}/cloud-consent",
        json={"consent": True},
        headers=_auth_hdr(tok_a),
    )
    assert r_grant.status_code == 200
    assert r_grant.json()["cloud_ai_consent"] is True

    # 13. XLSX template round-trip upload into Company B
    tmpl_xlsx = client.get("/api/v1/data-sources/templates/inventory?format=xlsx").content
    r_xlsx = client.post(
        "/api/v1/data-sources/preview",
        files={"file": ("hb_inv.xlsx", tmpl_xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"dataset_type": "inventory"},
        headers=_auth_hdr(tok_b, company_b),
    )
    assert r_xlsx.status_code == 200
    assert r_xlsx.json()["file_type"] == "xlsx"
    assert r_xlsx.json()["validation"]["is_valid"] is True
