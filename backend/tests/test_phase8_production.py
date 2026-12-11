"""Phase 8 End-to-End Production, Security, Persistence, and Backup Tests."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.core.database import Base, get_db
from backend.app.core.llm_provider import LLMProvider, LLMProviderError, estimate_cost_usd
from backend.app.main import app
from backend.app.models.investigation import DocumentRecord
from backend.app.rag.ingestion import DocumentIngestionPipeline
from scripts.backup_restore import create_backup, restore_backup


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide an isolated SQLite database and upload directory per test module/case."""
    db_file = tmp_path / "phase8_e2e.db"
    upload_dir = tmp_path / "uploads"
    upload_dir.mkdir(parents=True, exist_ok=True)

    test_engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

    def _override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "UPLOAD_STORAGE_DIR", str(upload_dir))
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS_PER_MINUTE", 1000)

    # Clear middleware rate limiter buckets for clean deterministic runs
    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as client:
        yield {
            "client": client,
            "db_file": db_file,
            "upload_dir": upload_dir,
            "session_factory": TestingSessionLocal,
            "tmp_path": tmp_path,
        }
    app.dependency_overrides.clear()


def _register_and_login(
    client: TestClient,
    email: str,
    full_name: str,
    password: str,
    requested_role: str = "ANALYST",
):
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": password,
            "requested_role": requested_role,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    return login.json()


def test_health_probes_and_security_headers(isolated_env):
    client: TestClient = isolated_env["client"]

    root = client.get("/")
    assert root.status_code == 200
    assert root.headers.get("X-Request-ID")
    assert root.headers.get("X-Process-Time-Ms") is not None
    assert root.headers.get("X-Content-Type-Options") == "nosniff"
    assert root.headers.get("X-Frame-Options") == "DENY"
    assert root.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    live = client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert live.json()["status"] == "alive"

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["services"]["database"]["status"] == "healthy"
    assert body["services"]["knowledge_graph"]["status"] == "healthy"
    assert body["services"]["llm_engine"]["details"]


def test_auth_lifecycle_mass_assignment_rotation_and_revocation(isolated_env):
    client: TestClient = isolated_env["client"]

    # 1. Bootstrap ADMIN succeeds when no users exist
    admin_tokens = _register_and_login(
        client, "admin@nexusai.local", "Nexus Admin", "StrongPass!123", "ADMIN"
    )
    assert admin_tokens["user"]["role"] == "ADMIN"

    # 2. Mass-assignment guard: subsequent registration cannot request ADMIN
    elevate_attempt = client.post(
        "/api/v1/auth/register",
        json={
            "email": "attacker@nexusai.local",
            "full_name": "Attacker",
            "password": "StrongPass!123",
            "requested_role": "ADMIN",
        },
    )
    assert elevate_attempt.status_code == 403

    # 3. Wrong password returns 401
    bad_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@nexusai.local", "password": "WrongPassword99"},
    )
    assert bad_login.status_code == 401
    assert "no-store" in (bad_login.headers.get("Cache-Control") or "")

    # 4. Access token grants /auth/me
    headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "admin@nexusai.local"

    # 5. Refresh token rotation invalidates old refresh token
    refreshed = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": admin_tokens["refresh_token"]},
    )
    assert refreshed.status_code == 200
    new_tokens = refreshed.json()
    assert new_tokens["access_token"] != admin_tokens["access_token"]

    reused_refresh = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": admin_tokens["refresh_token"]},
    )
    assert reused_refresh.status_code == 401

    # 6. Logout revokes active access token immediately
    new_headers = {"Authorization": f"Bearer {new_tokens['access_token']}"}
    logout = client.post(
        "/api/v1/auth/logout",
        headers=new_headers,
        json={"refresh_token": new_tokens["refresh_token"]},
    )
    assert logout.status_code == 200

    after_logout = client.get("/api/v1/auth/me", headers=new_headers)
    assert after_logout.status_code == 401

    # 7. Expired token rejected with 401
    expired_payload = {
        "sub": admin_tokens["user"]["id"],
        "email": "admin@nexusai.local",
        "role": "ADMIN",
        "type": "access",
        "jti": "expired-jti-test",
        "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
    }
    expired_token = jwt.encode(expired_payload, settings.SECRET_KEY, algorithm="HS256")
    expired_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_resp.status_code == 401


def test_rbac_enforcement_across_roles(isolated_env):
    client: TestClient = isolated_env["client"]

    admin = _register_and_login(client, "admin@nexusai.local", "Admin", "StrongPass!123", "ADMIN")
    analyst = _register_and_login(client, "analyst@nexusai.local", "Analyst", "StrongPass!123", "ANALYST")
    viewer = _register_and_login(client, "viewer@nexusai.local", "Viewer", "StrongPass!123", "VIEWER")

    admin_hdr = {"Authorization": f"Bearer {admin['access_token']}"}
    analyst_hdr = {"Authorization": f"Bearer {analyst['access_token']}"}
    viewer_hdr = {"Authorization": f"Bearer {viewer['access_token']}"}

    # Unauthenticated blocked (clear cookies set during login helper calls)
    client.cookies.clear()
    assert client.post("/api/v1/analytics/financial").status_code == 401
    assert client.get("/api/v1/graph/topology").status_code == 401
    assert client.post("/api/v1/evaluation/compare-configs", json={}).status_code == 401
    assert client.get("/api/v1/evaluation/compare-experiments?exp_a=1&exp_b=2").status_code == 401

    # VIEWER allowed read-only routes, denied mutations
    assert client.get("/api/v1/analytics/datasets/default", headers=viewer_hdr).status_code == 200
    assert client.get("/api/v1/graph/topology", headers=viewer_hdr).status_code == 200
    assert client.get("/api/v1/evaluation/compare-experiments?exp_a=missing1&exp_b=missing2", headers=viewer_hdr).status_code == 404
    assert client.post("/api/v1/evaluation/compare-configs", headers=viewer_hdr, json={}).status_code == 403
    assert client.post("/api/v1/investigations", headers=viewer_hdr, json={
        "title": "Blocked",
        "target_entity": "Apex",
        "query": "Test",
    }).status_code == 403
    assert client.post("/api/v1/scenarios/run", headers=viewer_hdr, json={
        "scenario_name": "Blocked",
        "scenario_type": "SUPPLIER_FAILURE",
        "affected_supplier_id": "SUP-001",
        "disruption_duration_days": 30,
    }).status_code == 403

    # ANALYST allowed scenarios & investigations, denied ADMIN-only endpoints
    assert client.post("/api/v1/scenarios/run", headers=analyst_hdr, json={
        "scenario_name": "Allowed Analyst Scenario",
        "scenario_type": "SUPPLIER_FAILURE",
        "affected_supplier_id": "SUP-001",
        "disruption_duration_days": 30,
    }).status_code == 200
    assert client.post("/api/v1/graph/build", headers=analyst_hdr).status_code == 403
    assert client.delete("/api/v1/documents/NON_EXISTENT", headers=analyst_hdr).status_code == 403

    # ADMIN allowed graph rebuild
    build_resp = client.post("/api/v1/graph/build", headers=admin_hdr)
    assert build_resp.status_code == 200
    assert build_resp.json()["nodes_created"] > 0


def test_document_upload_security_and_persistence(isolated_env):
    client: TestClient = isolated_env["client"]
    admin = _register_and_login(client, "admin@nexusai.local", "Admin", "StrongPass!123", "ADMIN")
    analyst = _register_and_login(client, "analyst@nexusai.local", "Analyst", "StrongPass!123", "ANALYST")

    admin_hdr = {"Authorization": f"Bearer {admin['access_token']}"}
    analyst_hdr = {"Authorization": f"Bearer {analyst['access_token']}"}

    # Path traversal sanitized cleanly
    assert DocumentIngestionPipeline().sanitize_filename("../../etc/passwd.txt") == "passwd.txt"

    # Executable rejected
    bad_ext = client.post(
        "/api/v1/documents/upload",
        headers=analyst_hdr,
        files={"file": ("payload.exe", b"MZ\x90\x00", "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Fake PDF magic bytes rejected
    fake_pdf = client.post(
        "/api/v1/documents/upload",
        headers=analyst_hdr,
        files={"file": ("report.pdf", b"This is plain text pretending to be PDF", "application/pdf")},
    )
    assert fake_pdf.status_code == 400

    # Valid TXT upload persists metadata in SQLite and sanitized UUID file on disk
    valid_txt = client.post(
        "/api/v1/documents/upload",
        headers=analyst_hdr,
        files={
            "file": (
                "../../risk_memo.txt",
                b"Pacific Silicon Foundry reported a 25 day fab maintenance disruption impacting Edge AI MCU lead times.",
                "text/plain",
            )
        },
        data={"entity_tags": "SUP-001,PART-MCU-88"},
    )
    assert valid_txt.status_code == 200, valid_txt.text
    doc_id = valid_txt.json()["doc_id"]

    # Confirm DB persistence & non-traversal internal storage path
    db = isolated_env["session_factory"]()
    try:
        record = db.query(DocumentRecord).filter(DocumentRecord.id == doc_id).first()
        assert record is not None
        assert record.original_filename == "risk_memo.txt"
        stored_file = (isolated_env["upload_dir"] / record.safe_storage_name).resolve()
        assert stored_file.exists()
        assert stored_file.parent == isolated_env["upload_dir"].resolve()
    finally:
        db.close()

    # Listed in API and searchable via RAG
    docs = client.get("/api/v1/documents", headers=analyst_hdr).json()
    assert any(d["doc_id"] == doc_id for d in docs)

    # ANALYST blocked from delete; ADMIN succeeds
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=analyst_hdr).status_code == 403
    assert client.delete(f"/api/v1/documents/{doc_id}", headers=admin_hdr).status_code == 200


def test_live_llm_provider_health_and_fail_closed(isolated_env, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "ALLOW_LIVE_FALLBACK_TO_DEMO", False)

    demo_provider = LLMProvider(provider="demo")
    demo_health = demo_provider.check_health()
    assert demo_health["status"] == "healthy"

    # Live OpenAI without key must report unconfigured & raise explicit LLMProviderError
    monkeypatch.setattr(settings, "OPENAI_API_KEY", None)
    live_openai = LLMProvider(provider="openai", model="gpt-4o-mini")
    health = live_openai.check_health()
    assert health["status"] == "unconfigured"

    with pytest.raises(LLMProviderError):
        live_openai.generate(prompt="Test prompt", system_instruction="System")

    # Cost calculation transparency check
    cost = estimate_cost_usd("gpt-4o-mini", tokens_used=1500)
    assert cost == pytest.approx(0.0006, rel=1e-6)


def test_full_e2e_investigation_jobs_and_evaluation(isolated_env):
    client: TestClient = isolated_env["client"]
    analyst = _register_and_login(client, "analyst@nexusai.local", "Analyst", "StrongPass!123", "ANALYST")
    hdr = {"Authorization": f"Bearer {analyst['access_token']}"}

    # Analytics endpoints
    assert client.post("/api/v1/analytics/financial", headers=hdr).status_code == 200
    assert client.post("/api/v1/analytics/suppliers", headers=hdr).status_code == 200
    assert client.post("/api/v1/analytics/operational", headers=hdr).status_code == 200
    assert client.post("/api/v1/analytics/propagation", headers=hdr, json={
        "supplier_id": "SUP-001",
        "disruption_days": 30,
    }).status_code == 200

    # Create & run investigation synchronously with persistent job tracking
    inv_resp = client.post("/api/v1/investigations", headers=hdr, json={
        "title": "Phase 8 E2E Semiconductor Disruption",
        "target_entity": "Apex Global Technologies",
        "query": "What happens financially if Pacific Silicon Foundry halts shipments for 30 days?",
    })
    assert inv_resp.status_code == 200
    inv_id = inv_resp.json()["id"]

    run_resp = client.post(f"/api/v1/investigations/{inv_id}/run?background=false", headers=hdr)
    assert run_resp.status_code == 200
    run_body = run_resp.json()
    assert run_body["status"] == "COMPLETED"
    job_id = run_body["job_id"]

    # BackgroundJob record persisted and queryable via /jobs/{job_id}
    job_resp = client.get(f"/api/v1/jobs/{job_id}", headers=hdr)
    assert job_resp.status_code == 200
    assert job_resp.json()["status"] == "COMPLETED"

    # Investigation results available
    results = client.get(f"/api/v1/investigations/{inv_id}/results", headers=hdr)
    assert results.status_code == 200
    assert results.json()["final_report"] is not None

    # Evaluation run via API (lightweight single domain + deterministic baseline)
    eval_resp = client.post("/api/v1/evaluation/run", headers=hdr, json={
        "configs": ["CONFIG_A_DETERMINISTIC"],
        "domains": ["FINANCIAL"],
        "experiment_name": "Phase8 E2E Verification",
    })
    assert eval_resp.status_code == 200, eval_resp.text
    exp_id = eval_resp.json()["experiment_id"]

    exps = client.get("/api/v1/evaluation/experiments", headers=hdr)
    assert exps.status_code == 200
    assert any(e["experiment_id"] == exp_id for e in exps.json())


def test_alembic_migrations_and_backup_restore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # 1. Test Alembic upgrade head against a clean temporary SQLite file
    alembic_db = tmp_path / "alembic_clean.db"
    monkeypatch.setattr(settings, "DATABASE_URL", f"sqlite:///{alembic_db.as_posix()}")

    alembic_cfg = Config("alembic.ini")
    command.upgrade(alembic_cfg, "head")

    conn = sqlite3.connect(str(alembic_db))
    try:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        }
        assert {"users", "revoked_tokens", "documents", "background_jobs", "investigations", "experiment_runs"}.issubset(tables)
        conn.execute(
            "INSERT INTO users (id, email, full_name, hashed_password, role, is_active) VALUES (?, ?, ?, ?, ?, ?)",
            ("usr-1", "backup@nexusai.local", "Backup Tester", "hash", "ADMIN", 1),
        )
        conn.commit()
    finally:
        conn.close()

    # 2. Prepare synthetic graph JSON & upload artifact in temp dir
    src_graph = tmp_path / "src_graph.json"
    src_graph.write_text(json.dumps({"nodes": [{"id": "SUP-001"}], "edges": []}), encoding="utf-8")

    src_uploads = tmp_path / "src_uploads"
    src_uploads.mkdir(parents=True, exist_ok=True)
    (src_uploads / "sample.txt").write_text("evidence payload", encoding="utf-8")

    backup_dir = tmp_path / "backups"
    archive = create_backup(backup_dir, db_path=alembic_db, graph_path=src_graph, uploads_dir=src_uploads)
    assert archive.exists()

    # 3. Restore to completely separate target directory
    restore_root = tmp_path / "restored"
    target_db = restore_root / "nexusai.db"
    target_graph = restore_root / "knowledge_graph.json"
    target_uploads = restore_root / "uploads"

    res = restore_backup(archive, target_db, target_graph, target_uploads)
    assert res["status"] == "restored"
    assert set(res["restored_items"]) == {"database", "knowledge_graph", "uploads"}
    assert (target_uploads / "sample.txt").read_text(encoding="utf-8") == "evidence payload"
    assert json.loads(target_graph.read_text(encoding="utf-8"))["nodes"][0]["id"] == "SUP-001"

    conn_restored = sqlite3.connect(str(target_db))
    try:
        user_row = conn_restored.execute("SELECT email FROM users WHERE id='usr-1'").fetchone()
        assert user_row is not None and user_row[0] == "backup@nexusai.local"
    finally:
        conn_restored.close()
