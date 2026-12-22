import json
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.api.v1 import llm as llm_module
from backend.app.core.database import Base, get_db
from backend.app.graph.builder import get_graph_engine
from backend.app.main import app
from backend.app.models.investigation import (
    SynthesisRun,
    UploadedDataRecord,
    UploadedDataSource,
    User,
)
from backend.app.security.auth import UserRole, create_access_token, hash_password


def _setup_test_client(monkeypatch=None):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        admin_user = User(
            id="u-admin",
            email="admin@nexusai.local",
            full_name="Test Admin",
            hashed_password=hash_password("AdminPass!2026"),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        viewer_user = User(
            id="u-viewer",
            email="viewer@nexusai.local",
            full_name="Test Viewer",
            hashed_password=hash_password("ViewerPass!2026"),
            role=UserRole.VIEWER.value,
            is_active=True,
        )
        db.add_all([admin_user, viewer_user])
        db.commit()
        admin_token, _, _ = create_access_token(admin_user)
        viewer_token, _, _ = create_access_token(viewer_user)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    if monkeypatch is not None:
        monkeypatch.setattr(llm_module, "SessionLocal", TestingSessionLocal)
    client = TestClient(app)

    return (
        client,
        TestingSessionLocal,
        {"Authorization": f"Bearer {admin_token}"},
        {"Authorization": f"Bearer {viewer_token}"},
    )


def _parse_sse(raw_text: str):
    events = []
    for line in raw_text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_module1_csv_preview_ingest_graph_and_delete():
    client, SessionLocal, admin_hdr, viewer_hdr = _setup_test_client()
    try:
        csv_content = (
            "supplier_id,supplier_name,region,annual_spend_usd,risk_score\n"
            "SUP-TEST-901,Nordic Wafer AB,Sweden,12500000,72\n"
            "SUP-TEST-902,Andes Copper Corp,Chile,8400000,64\n"
        ).encode("utf-8")

        # RBAC: Viewer cannot preview or ingest
        r_forbid = client.post(
            "/api/v1/data-sources/preview",
            headers=viewer_hdr,
            files={"file": ("suppliers_extra.csv", csv_content, "text/csv")},
        )
        assert r_forbid.status_code == 403

        # Preview returns columns, count, suggested mapping, sanitizes path traversal
        r_prev = client.post(
            "/api/v1/data-sources/preview",
            headers=admin_hdr,
            files={"file": ("../../suppliers_extra.csv", csv_content, "text/csv")},
        )
        assert r_prev.status_code == 200
        prev = r_prev.json()
        assert prev["filename"] == "suppliers_extra.csv"
        assert prev["file_type"] == "csv"
        assert prev["total_count"] == 2
        assert prev["duplicate_detected"] is False
        assert prev["suggested_mapping"]["supplier_id"] == "supplier_id"
        assert prev["suggested_mapping"]["supplier_name"] == "supplier_name"

        # Ingest persists SQL rows, vectors, and live graph nodes
        r_ing = client.post(
            "/api/v1/data-sources/ingest",
            headers=admin_hdr,
            files={"file": ("suppliers_extra.csv", csv_content, "text/csv")},
            data={"column_mapping": json.dumps(prev["suggested_mapping"])},
        )
        assert r_ing.status_code == 200
        ing = r_ing.json()
        source_id = ing["source_id"]
        assert ing["records_ingested"] == 2
        assert ing["vectors_indexed"] == 2
        assert ing["graph_nodes_added"] >= 3
        assert ing["graph_edges_added"] >= 2

        # Duplicate SHA-256 detected on re-preview
        r_dup = client.post(
            "/api/v1/data-sources/preview",
            headers=admin_hdr,
            files={"file": ("suppliers_extra.csv", csv_content, "text/csv")},
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["duplicate_detected"] is True

        # Fetch specific row by page_or_row
        r_rec = client.get(
            f"/api/v1/data-sources/{source_id}/records?page_or_row=row:1",
            headers=viewer_hdr,
        )
        assert r_rec.status_code == 200
        rec_data = r_rec.json()
        assert rec_data["total"] == 1
        assert "Nordic Wafer AB" in rec_data["records"][0]["text_chunk"]

        # Verify live nodes exist in knowledge graph
        kg = get_graph_engine()
        assert "SUP-TEST-901" in kg._nodes
        assert "SUP-TEST-902" in kg._nodes

        # Evidence context endpoint returns surrounding rows
        chunk_id = rec_data["records"][0]["vector_chunk_id"]
        r_ctx = client.get(f"/api/v1/evidence/EVID-{chunk_id}/context", headers=viewer_hdr)
        assert r_ctx.status_code == 200
        ctx = r_ctx.json()
        assert ctx["source_id"] == source_id
        assert ctx["page_or_row"] == "row:1"
        assert len(ctx["surrounding_records"]) >= 2

        # Clean delete removes SQL, vectors, and graph nodes
        r_del = client.delete(f"/api/v1/data-sources/{source_id}", headers=admin_hdr)
        assert r_del.status_code == 200
        assert "SUP-TEST-901" not in kg._nodes
        assert "SUP-TEST-902" not in kg._nodes
        with SessionLocal() as db:
            assert db.query(UploadedDataSource).filter_by(id=source_id).first() is None
            assert db.query(UploadedDataRecord).filter_by(source_id=source_id).count() == 0
    finally:
        app.dependency_overrides.clear()


def test_module1_rejects_bad_extension_and_empty_file():
    client, _SessionLocal, admin_hdr, _viewer_hdr = _setup_test_client()
    try:
        r_bad = client.post(
            "/api/v1/data-sources/preview",
            headers=admin_hdr,
            files={"file": ("malware.exe", b"MZ", "application/octet-stream")},
        )
        assert r_bad.status_code == 400

        r_empty = client.post(
            "/api/v1/data-sources/preview",
            headers=admin_hdr,
            files={"file": ("empty.csv", b"", "text/csv")},
        )
        assert r_empty.status_code == 400
    finally:
        app.dependency_overrides.clear()


def test_module2_stream_citations_feedback_and_summary(monkeypatch):
    client, SessionLocal, admin_hdr, viewer_hdr = _setup_test_client(monkeypatch=monkeypatch)
    try:
        r_stream = client.post(
            "/api/v1/llm/stream",
            headers=viewer_hdr,
            json={
                "prompt": "Summarize risk if Pacific Silicon halts for 30 days",
                "mode": "demo",
                "include_enterprise_context": True,
            },
        )
        assert r_stream.status_code == 200
        events = _parse_sse(r_stream.text)
        meta_ev = next(e["meta"] for e in events if "meta" in e)
        done_ev = next(e for e in events if e.get("done") is True)
        full_text = "".join(e["token"] for e in events if "token" in e)

        assert "run_id" in meta_ev
        run_id = meta_ev["run_id"]
        assert done_ev["run_id"] == run_id
        assert "citations" in meta_ev
        if meta_ev["citations"]:
            assert "[1]" in full_text

        # Verify stream run persisted cleanly in isolated DB
        with SessionLocal() as db:
            saved = db.query(SynthesisRun).filter_by(id=run_id).first()
            assert saved is not None
            assert saved.status == "completed"
            assert saved.output_text == full_text

        # Submit thumbs-down, then update to thumbs-up (same user/run upsert)
        r_fb1 = client.post(
            "/api/v1/evaluation/feedback",
            headers=viewer_hdr,
            json={"run_id": run_id, "rating": "down", "reason_tag": "missing_context", "comment": "Need buffer days"},
        )
        assert r_fb1.status_code == 200
        assert r_fb1.json()["updated"] is False

        r_fb2 = client.post(
            "/api/v1/evaluation/feedback",
            headers=viewer_hdr,
            json={"run_id": run_id, "rating": "up", "reason_tag": "accurate", "comment": "Verified"},
        )
        assert r_fb2.status_code == 200
        assert r_fb2.json()["updated"] is True
        assert r_fb2.json()["rating"] == "up"

        # Check live aggregated summary
        r_sum = client.get("/api/v1/evaluation/summary", headers=admin_hdr)
        assert r_sum.status_code == 200
        summary = r_sum.json()
        assert summary["total_runs"] == 1
        assert summary["feedback_count"] == 1
        assert summary["up_count"] == 1
        assert summary["down_count"] == 0
        assert summary["approval_rate_pct"] == 100.0
        assert summary["reason_tag_counts"]["accurate"] == 1
        assert len(summary["model_breakdown"]) == 1
        assert len(summary["latest_feedback"]) == 1
    finally:
        app.dependency_overrides.clear()
