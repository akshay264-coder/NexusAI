from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models.investigation import SynthesisFeedback, SynthesisRun, User
from backend.app.security.auth import UserRole, create_access_token, hash_password


def _setup_client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        admin = User(
            id="u-adm",
            email="admin@nexusai.local",
            full_name="Admin User",
            hashed_password=hash_password("AdminPass!2026"),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        viewer = User(
            id="u-vwr",
            email="viewer@nexusai.local",
            full_name="Viewer User",
            hashed_password=hash_password("ViewerPass!2026"),
            role=UserRole.VIEWER.value,
            is_active=True,
        )
        other_viewer = User(
            id="u-vwr2",
            email="other@nexusai.local",
            full_name="Other Viewer",
            hashed_password=hash_password("OtherPass!2026"),
            role=UserRole.VIEWER.value,
            is_active=True,
        )
        db.add_all([admin, viewer, other_viewer])
        db.commit()
        admin_tok, _, _ = create_access_token(admin)
        viewer_tok, _, _ = create_access_token(viewer)
        other_tok, _, _ = create_access_token(other_viewer)

    def _override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_db
    return (
        TestClient(app),
        TestingSession,
        {"Authorization": f"Bearer {admin_tok}"},
        {"Authorization": f"Bearer {viewer_tok}"},
        {"Authorization": f"Bearer {other_tok}"},
    )


def test_module3_snapshots_crud_compare_and_exports():
    client, SessionLocal, admin_hdr, viewer_hdr, _other_hdr = _setup_client()
    try:
        # Viewer cannot create snapshot
        r_forbid = client.post(
            "/api/v1/scenarios/snapshots",
            headers=viewer_hdr,
            json={"name": "Nope", "parameters_json": {}, "metrics_json": {}},
        )
        assert r_forbid.status_code == 403

        # Admin creates two snapshots
        r_a = client.post(
            "/api/v1/scenarios/snapshots",
            headers=admin_hdr,
            json={
                "name": "Baseline 45d Halt",
                "parameters_json": {"disruption_duration_days": 45},
                "metrics_json": {
                    "net_downtime_days": 15.0,
                    "delta_revenue_usd": -18750000.0,
                    "delta_net_income_usd": -14437500.0,
                    "stressed_current_ratio": 2.43,
                },
            },
        )
        assert r_a.status_code == 200
        snap_a_id = r_a.json()["id"]

        r_b = client.post(
            "/api/v1/scenarios/snapshots",
            headers=admin_hdr,
            json={
                "name": "Dual-Source Mitigated",
                "parameters_json": {"disruption_duration_days": 45, "alternative_supplier_available": True},
                "metrics_json": {
                    "net_downtime_days": 5.0,
                    "delta_revenue_usd": -6250000.0,
                    "delta_net_income_usd": -4800000.0,
                    "stressed_current_ratio": 2.61,
                },
            },
        )
        assert r_b.status_code == 200
        snap_b_id = r_b.json()["id"]

        # Viewer can list and compare snapshots
        r_list = client.get("/api/v1/scenarios/snapshots", headers=viewer_hdr)
        assert r_list.status_code == 200
        assert len(r_list.json()) == 2

        r_cmp = client.post(
            "/api/v1/scenarios/compare",
            headers=viewer_hdr,
            json={"snapshot_a_id": snap_a_id, "snapshot_b_id": snap_b_id},
        )
        assert r_cmp.status_code == 200
        rows = {r["key"]: r for r in r_cmp.json()["rows"]}
        assert rows["net_downtime_days"]["abs_delta"] == -10.0
        assert rows["delta_revenue_usd"]["abs_delta"] == 12500000.0

        # Seed a synthesis run to include citations in export
        with SessionLocal() as db:
            db.add(
                SynthesisRun(
                    id="exp-run-1",
                    title="Export Run",
                    prompt="Compare halts",
                    output_text="=SUM(1,2) Dual-source cuts downtime by 10 days [1].",
                    citations_json=[
                        {
                            "index": 1,
                            "evidence_id": "EVID-1",
                            "source_name": "suppliers.csv",
                            "page_or_row": "row:1",
                            "excerpt": "@HYPERLINK('http://evil') Supplier mitigation note",
                            "relevance": 0.9,
                        }
                    ],
                    llm_mode="demo",
                    provider="demo-deterministic",
                    model="deterministic-rule-engine-v1",
                    status="completed",
                    created_by="admin@nexusai.local",
                )
            )
            db.commit()

        # Export PDF
        r_pdf = client.post(
            "/api/v1/reports/export",
            headers=viewer_hdr,
            json={
                "format": "pdf",
                "title": "Q4 Risk Brief",
                "snapshot_a_id": snap_a_id,
                "snapshot_b_id": snap_b_id,
                "run_id": "exp-run-1",
            },
        )
        assert r_pdf.status_code == 200
        assert r_pdf.headers["content-type"] == "application/pdf"
        assert "attachment;" in r_pdf.headers["content-disposition"]
        assert r_pdf.content.startswith(b"%PDF-")

        # Export Markdown
        r_md = client.post(
            "/api/v1/reports/export",
            headers=viewer_hdr,
            json={
                "format": "md",
                "title": "Q4 Risk Brief",
                "snapshot_a_id": snap_a_id,
                "snapshot_b_id": snap_b_id,
                "run_id": "exp-run-1",
            },
        )
        assert r_md.status_code == 200
        assert "text/markdown" in r_md.headers["content-type"]
        md_text = r_md.text
        assert "## Scenario Comparison" in md_text
        assert "suppliers.csv" in md_text

        # Export CSV with formula-injection neutralization
        r_csv = client.post(
            "/api/v1/reports/export",
            headers=viewer_hdr,
            json={
                "format": "csv",
                "title": "+Q4 Brief",
                "snapshot_a_id": snap_a_id,
                "snapshot_b_id": snap_b_id,
                "run_id": "exp-run-1",
            },
        )
        assert r_csv.status_code == 200
        assert "text/csv" in r_csv.headers["content-type"]
        csv_text = r_csv.text
        assert "'+Q4 Brief" in csv_text
        assert "'=SUM(1,2)" in csv_text
        assert "'@HYPERLINK" in csv_text

        # Delete snapshot
        r_del = client.delete(f"/api/v1/scenarios/snapshots/{snap_a_id}", headers=admin_hdr)
        assert r_del.status_code == 200
        assert len(client.get("/api/v1/scenarios/snapshots", headers=viewer_hdr).json()) == 1
    finally:
        app.dependency_overrides.clear()


def test_module4_saved_synthesis_runs_list_get_filter_and_delete():
    client, SessionLocal, admin_hdr, viewer_hdr, other_hdr = _setup_client()
    try:
        with SessionLocal() as db:
            db.add_all(
                [
                    SynthesisRun(
                        id="run-1",
                        title="Taiwan Wafer Risk",
                        prompt="What if SUP-001 stops for 45 days?",
                        output_text="Revenue loss $18.75M [1].",
                        citations_json=[{"index": 1, "evidence_id": "E1", "source_name": "sup.csv", "page_or_row": "row:1", "excerpt": "Single source", "relevance": 0.9}],
                        llm_mode="demo",
                        provider="demo-deterministic",
                        model="deterministic-rule-engine-v1",
                        status="completed",
                        created_by="viewer@nexusai.local",
                    ),
                    SynthesisRun(
                        id="run-2",
                        title="Optics Freight Surge",
                        prompt="Evaluate freight cost surge in Japan.",
                        output_text="Moderate margin pressure.",
                        citations_json=[],
                        llm_mode="ollama",
                        provider="ollama",
                        model="qwen2.5:1.5b",
                        status="stopped",
                        created_by="admin@nexusai.local",
                    ),
                ]
            )
            db.add(
                SynthesisFeedback(
                    run_id="run-1",
                    evidence_id=None,
                    rating="up",
                    reason_tag="accurate",
                    comment="Spot on",
                    created_by="viewer@nexusai.local",
                )
            )
            db.commit()

        # Filter runs by query
        r_search = client.get("/api/v1/llm/runs?q=Taiwan&limit=10", headers=viewer_hdr)
        assert r_search.status_code == 200
        assert len(r_search.json()) == 1
        assert r_search.json()[0]["id"] == "run-1"

        # Fetch full run with current user's feedback
        r_detail = client.get("/api/v1/llm/runs/run-1", headers=viewer_hdr)
        assert r_detail.status_code == 200
        detail = r_detail.json()
        assert detail["output_text"] == "Revenue loss $18.75M [1]."
        assert detail["my_feedback"]["rating"] == "up"
        assert detail["my_feedback"]["reason_tag"] == "accurate"

        # Non-owner viewer cannot delete someone else's run
        r_forbid = client.delete("/api/v1/llm/runs/run-1", headers=other_hdr)
        assert r_forbid.status_code == 403

        # Owner can delete own run
        r_del_own = client.delete("/api/v1/llm/runs/run-1", headers=viewer_hdr)
        assert r_del_own.status_code == 200

        # Admin can delete any run
        r_del_adm = client.delete("/api/v1/llm/runs/run-2", headers=admin_hdr)
        assert r_del_adm.status_code == 200
        assert len(client.get("/api/v1/llm/runs", headers=admin_hdr).json()) == 0
    finally:
        app.dependency_overrides.clear()
