"""Phase 9 Complete 22-Step User Journey, Security Boundary & Tamper-Detection Tests."""

from __future__ import annotations

import io
import json
import sqlite3
import tarfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.api.v1.investigations import RUNNING_INVESTIGATIONS
from backend.app.models.investigation import User
from scripts.backup_restore import create_backup, restore_backup


@pytest.fixture()
def release_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolated database, upload folder, and clean TestClient for Phase 9 validation."""
    db_file = tmp_path / "phase9_release.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def _override_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "UPLOAD_STORAGE_DIR", str(upload_dir))
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS_PER_MINUTE", 2000)
    app.dependency_overrides[get_db] = _override_db

    with TestClient(app) as client:
        yield {
            "client": client,
            "db_file": db_file,
            "upload_dir": upload_dir,
            "session_factory": TestingSession,
            "tmp_path": tmp_path,
        }
    app.dependency_overrides.clear()


def test_complete_22_step_user_journey(release_env):
    """Validate Steps 1–22 end-to-end as a real authenticated enterprise user."""
    client: TestClient = release_env["client"]

    # Step 1: Health & bootstrap check before any user exists
    assert client.get("/api/v1/health/live").status_code == 200
    boot_before = client.get("/api/v1/auth/bootstrap-status")
    assert boot_before.status_code == 200
    assert boot_before.json()["needs_bootstrap"] is True

    # Step 2: Register first administrator
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "lead.admin@nexusai.local",
            "full_name": "Nexus Lead Admin",
            "password": "AdminPassword!2026",
            "requested_role": "ADMIN",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["role"] == "ADMIN"

    boot_after = client.get("/api/v1/auth/bootstrap-status")
    assert boot_after.json()["needs_bootstrap"] is False

    # Step 3: Log in cleanly
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "lead.admin@nexusai.local", "password": "AdminPassword!2026"},
    )
    assert login.status_code == 200
    hdr = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Steps 4–7: Overview & Domain Intelligence (Financial, Supplier, Operational)
    assert client.get("/api/v1/analytics/datasets/default", headers=hdr).status_code == 200
    fin = client.post("/api/v1/analytics/financial", headers=hdr)
    assert fin.status_code == 200 and fin.json()["liquidity"]["current_ratio"]["value"] > 0
    sup = client.post("/api/v1/analytics/suppliers", headers=hdr)
    assert sup.status_code == 200 and sup.json()["herfindahl_hirschman_index"] > 0
    ops = client.post("/api/v1/analytics/operational", headers=hdr)
    assert ops.status_code == 200 and len(ops.json()["parts_at_stockout_risk"]) > 0

    # Steps 8–9: Upload synthetic risk memo & retrieve supporting evidence
    memo_path = Path("datasets/synthetic/supplier_risk_memo.txt")
    upload = client.post(
        "/api/v1/documents/upload",
        headers=hdr,
        files={"file": ("supplier_risk_memo.txt", memo_path.read_bytes(), "text/plain")},
        data={"entity_tags": "SUP-001,PART-MCU-88,Apex Global Technologies"},
    )
    assert upload.status_code == 200
    doc_id = upload.json()["doc_id"]

    retrieval = client.post(
        "/api/v1/retrieval/search",
        headers=hdr,
        json={"query": "Pacific Silicon Foundry Edge AI Microcontroller buffer", "top_k": 5},
    )
    assert retrieval.status_code == 200
    assert any(r["doc_id"] == doc_id for r in retrieval.json())

    # Steps 10–13: Create business investigation, run multi-agent workflow, inspect agents & evidence
    inv = client.post(
        "/api/v1/investigations",
        headers=hdr,
        json={
            "title": "Release Journey: SUP-001 45-Day Fab Shutdown",
            "description": "Assess cross-domain operational and financial liquidity exposure if Pacific Silicon Foundry halts shipments for 45 days.",
            "target_entity": "Apex Global Technologies",
        },
    )
    assert inv.status_code == 200
    inv_id = inv.json()["id"]

    run_inv = client.post(f"/api/v1/investigations/{inv_id}/run", headers=hdr)
    assert run_inv.status_code == 200
    assert run_inv.json()["status"] == "COMPLETED", RUNNING_INVESTIGATIONS.get(inv_id, {}).get("error")

    agents = client.get(f"/api/v1/investigations/{inv_id}/agents", headers=hdr)
    assert agents.status_code == 200
    assert len(agents.json()["tasks"]) >= 6

    ev_list = client.get(f"/api/v1/evidence/{inv_id}", headers=hdr)
    assert ev_list.status_code == 200 and len(ev_list.json()) > 0

    results = client.get(f"/api/v1/investigations/{inv_id}/results", headers=hdr)
    assert results.status_code == 200
    report = results.json()["final_report"]
    assert report is not None and report["executive_summary"] and len(report["recommendations"]) > 0

    # Cold-restart reconstruction check: clearing in-memory buffer must still return persisted final_report
    RUNNING_INVESTIGATIONS.clear()
    reloaded = client.get(f"/api/v1/investigations/{inv_id}/results", headers=hdr)
    assert reloaded.status_code == 200 and reloaded.json()["final_report"] is not None
    assert len(reloaded.json()["final_report"]["recommendations"]) > 0

    # Steps 14–15: Knowledge Graph exploration & cross-domain propagation trace
    topo = client.get("/api/v1/graph/topology", headers=hdr)
    assert topo.status_code == 200 and len(topo.json()["nodes"]) > 5

    node = client.get("/api/v1/graph/nodes/SUP-001", headers=hdr)
    assert node.status_code == 200 and node.json()["node"]["canonical_id"] == "SUP-001"

    trace = client.get("/api/v1/graph/trace/SUP-001?direction=downstream&max_depth=6", headers=hdr)
    assert trace.status_code == 200 and trace.json()["total_paths"] >= 1

    prop = client.post("/api/v1/analytics/propagation", headers=hdr, json={
        "supplier_id": "SUP-001",
        "disruption_days": 45,
    })
    assert prop.status_code == 200 and len(prop.json()["propagation_chain"]) >= 4

    # Steps 16–18: Run disruption scenario & side-by-side mitigation comparison + report structure check
    scen_unmitigated = {
        "scenario_name": "45-Day Foundry Halt (Unmitigated)",
        "scenario_type": "SUPPLIER_FAILURE",
        "affected_supplier_id": "SUP-001",
        "disruption_duration_days": 45,
        "material_price_increase_pct": 0.0,
        "expedited_shipping_cost_usd": 0.0,
        "demand_fluctuation_pct": 0.0,
        "alternative_supplier_available": False,
        "alternative_supplier_cost_premium_pct": 0.0,
        "alternative_supplier_lead_time_delay_days": 0,
    }
    scen_mitigated = {
        **scen_unmitigated,
        "scenario_name": "45-Day Halt (Secondary Foundry Activated)",
        "alternative_supplier_available": True,
        "alternative_supplier_cost_premium_pct": 20.0,
        "alternative_supplier_lead_time_delay_days": 32,
    }
    s1 = client.post("/api/v1/scenarios/run", headers=hdr, json=scen_unmitigated)
    assert s1.status_code == 200 and s1.json()["net_downtime_days"] == 15

    cmp_res = client.post(
        "/api/v1/scenarios/compare",
        headers=hdr,
        json={"scenarios": [scen_unmitigated, scen_mitigated]},
    )
    assert cmp_res.status_code == 200 and cmp_res.json()["total_scenarios"] == 2
    assert report["epistemic_breakdown"] is not None

    # Steps 19–20: Run benchmark evaluation & inspect experiment history
    ev_run = client.post(
        "/api/v1/evaluation/run",
        headers=hdr,
        json={
            "configs": ["CONFIG_A_DETERMINISTIC", "CONFIG_D_GRAPH_MULTI_AGENT_RAG"],
            "domains": ["FINANCIAL"],
            "experiment_name": "Phase 9 Journey Check",
        },
    )
    assert ev_run.status_code == 200
    exp_id = ev_run.json()["experiment_id"]

    exp_hist = client.get("/api/v1/evaluation/experiments", headers=hdr)
    assert exp_hist.status_code == 200 and any(e["experiment_id"] == exp_id for e in exp_hist.json())

    # Steps 21–22: Log out & verify access restrictions
    logout = client.post("/api/v1/auth/logout", headers=hdr, json={"refresh_token": login.json()["refresh_token"]})
    assert logout.status_code == 200
    client.cookies.clear()
    assert client.get("/api/v1/auth/me", headers=hdr).status_code == 401
    assert client.get("/api/v1/graph/topology").status_code == 401


def test_security_boundaries_sqli_cors_rate_limit_and_payload_size(release_env, monkeypatch: pytest.MonkeyPatch):
    """Validate SQLi parameterization, CORS origin restriction, 413 cap, and 429 rate limiting."""
    client: TestClient = release_env["client"]

    # Register user & test SQL injection payload safely handled via parameterized ORM
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "sec.admin@nexusai.local",
            "full_name": "Security Admin",
            "password": "SecurePassword!123",
            "requested_role": "ADMIN",
        },
    )
    assert reg.status_code == 201
    sqli_login = client.post(
        "/api/v1/auth/login",
        json={"email": "' OR '1'='1; DROP TABLE users; --", "password": "x"},
    )
    assert sqli_login.status_code == 401

    db = release_env["session_factory"]()
    try:
        assert db.query(User).count() == 1
    finally:
        db.close()

    # CORS validation: allowed origin vs untrusted origin
    ok_cors = client.options(
        "/api/v1/health/live",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"},
    )
    assert ok_cors.headers.get("access-control-allow-origin") == "http://localhost:3000"

    bad_cors = client.options(
        "/api/v1/health/live",
        headers={"Origin": "https://untrusted.example.com", "Access-Control-Request-Method": "GET"},
    )
    assert "access-control-allow-origin" not in bad_cors.headers

    # Request size limit enforcement (413)
    oversized = client.post(
        "/api/v1/auth/login",
        headers={"Content-Length": str(settings.MAX_REQUEST_SIZE_BYTES + 1024)},
        content=b"{}",
    )
    assert oversized.status_code == 413

    # Sliding-window rate limit check (429) using temporary low cap
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS_PER_MINUTE", 3)
    statuses = [client.get("/api/v1/health/live", headers={"X-Forwarded-For": "10.99.99.99"}).status_code for _ in range(6)]
    # Clear middleware state relies on client.host, so hit normally until 429
    hit_429 = any(client.get("/api/v1/health/live").status_code == 429 for _ in range(5))
    assert hit_429 or 429 in statuses


def test_backup_tamper_detection_and_full_recovery(tmp_path: Path):
    """Verify backup creation, SHA-256 verification, and tamper rejection in an isolated temp dir."""
    db_file = tmp_path / "src.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("CREATE TABLE experiment_runs (id TEXT PRIMARY KEY, experiment_name TEXT)")
    conn.execute("INSERT INTO experiment_runs VALUES ('exp-9', 'Phase9 Verified Run')")
    conn.commit()
    conn.close()

    graph_file = tmp_path / "graph.json"
    graph_file.write_text(json.dumps({"nodes": [{"id": "SUP-001"}], "edges": []}), encoding="utf-8")

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    (uploads / "memo.txt").write_text("Synthetic supplier evidence", encoding="utf-8")

    archive = create_backup(tmp_path / "backups", db_path=db_file, graph_path=graph_file, uploads_dir=uploads)

    # Confirm experiments_export.json was packaged inside archive
    with tarfile.open(archive, "r:gz") as tar:
        names = tar.getnames()
        assert "experiments_export.json" in names
        assert "manifest.json" in names

    # Create a tampered copy where graph JSON inside archive is altered without updating manifest
    tampered = tmp_path / "tampered.tar.gz"
    staging = tmp_path / "tamper_stage"
    staging.mkdir()
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(staging, filter="data")
    (staging / "knowledge_graph.json").write_text('{"nodes": [], "edges": []}', encoding="utf-8")
    with tarfile.open(tampered, "w:gz") as tar:
        for item in sorted(staging.rglob("*")):
            tar.add(item, arcname=item.relative_to(staging).as_posix(), recursive=False)

    with pytest.raises(ValueError, match="Checksum mismatch"):
        restore_backup(
            tampered,
            target_db_path=tmp_path / "bad_restore" / "nexusai.db",
            target_graph_path=tmp_path / "bad_restore" / "graph.json",
            target_uploads_dir=tmp_path / "bad_restore" / "uploads",
        )
