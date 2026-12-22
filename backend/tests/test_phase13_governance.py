import os
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.database import Base, get_db
from backend.app.main import app
from backend.app.models.investigation import AuditLog, User
from backend.app.security.auth import UserRole, create_access_token, hash_password


def _setup_file_db_client(tmp_path: Path):
    db_file = tmp_path / "gov_test.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    with TestingSession() as db:
        admin = User(
            id="adm-1",
            email="admin@nexusai.local",
            full_name="Root Admin",
            hashed_password=hash_password("AdminPass!2026"),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        analyst = User(
            id="anl-1",
            email="analyst@nexusai.local",
            full_name="Lead Analyst",
            hashed_password=hash_password("AnalystPass!2026"),
            role=UserRole.ANALYST.value,
            is_active=True,
        )
        viewer = User(
            id="vwr-1",
            email="viewer@nexusai.local",
            full_name="Read Viewer",
            hashed_password=hash_password("ViewerPass!2026"),
            role=UserRole.VIEWER.value,
            is_active=True,
        )
        db.add_all([admin, analyst, viewer])
        db.commit()
        adm_tok, _, _ = create_access_token(admin)
        anl_tok, _, _ = create_access_token(analyst)
        vwr_tok, _, _ = create_access_token(viewer)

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
        {"Authorization": f"Bearer {adm_tok}"},
        {"Authorization": f"Bearer {anl_tok}"},
        {"Authorization": f"Bearer {vwr_tok}"},
    )


def test_admin_rbac_enforcement(tmp_path: Path):
    client, _Session, _adm, anl, vwr = _setup_file_db_client(tmp_path)
    try:
        for hdr in (anl, vwr):
            assert client.get("/api/v1/admin/users", headers=hdr).status_code == 403
            assert client.get("/api/v1/admin/audit-logs", headers=hdr).status_code == 403
            assert client.get("/api/v1/admin/backup/sqlite", headers=hdr).status_code == 403
            assert (
                client.post(
                    "/api/v1/admin/users",
                    headers=hdr,
                    json={"email": "x@y.com", "full_name": "X Y", "password": "Password123!", "role": "VIEWER"},
                ).status_code
                == 403
            )
    finally:
        app.dependency_overrides.clear()


def test_admin_user_lifecycle_guardrails_and_deactivation(tmp_path: Path):
    client, _Session, adm, _anl, _vwr = _setup_file_db_client(tmp_path)
    try:
        # List users hides password hash
        users = client.get("/api/v1/admin/users", headers=adm).json()
        assert len(users) == 3
        assert all("hashed_password" not in u and "password" not in u for u in users)

        # Self-deactivation / self-demotion / last-admin protection blocked
        assert client.patch("/api/v1/admin/users/adm-1", headers=adm, json={"is_active": False}).status_code == 400
        assert client.patch("/api/v1/admin/users/adm-1", headers=adm, json={"role": "VIEWER"}).status_code == 400

        # Create user
        r_create = client.post(
            "/api/v1/admin/users",
            headers=adm,
            json={"email": "=evil@nexusai.local", "full_name": "New Hire", "password": "InitialPass!2026", "role": "VIEWER"},
        )
        assert r_create.status_code == 201
        new_id = r_create.json()["id"]

        # Duplicate email rejected
        r_dup = client.post(
            "/api/v1/admin/users",
            headers=adm,
            json={"email": "=evil@nexusai.local", "full_name": "Dup", "password": "InitialPass!2026", "role": "VIEWER"},
        )
        assert r_dup.status_code == 409

        # Promote role
        r_role = client.patch(f"/api/v1/admin/users/{new_id}", headers=adm, json={"role": "ANALYST"})
        assert r_role.status_code == 200
        assert r_role.json()["role"] == "ANALYST"

        # Reset password and verify login works with new password
        r_pw = client.post(
            f"/api/v1/admin/users/{new_id}/reset-password",
            headers=adm,
            json={"new_password": "ResetPass!2026"},
        )
        assert r_pw.status_code == 200
        r_login_ok = client.post(
            "/api/v1/auth/login",
            json={"email": "=evil@nexusai.local", "password": "ResetPass!2026"},
        )
        assert r_login_ok.status_code == 200

        # Deactivate user and verify login is blocked
        r_deact = client.patch(f"/api/v1/admin/users/{new_id}", headers=adm, json={"is_active": False})
        assert r_deact.status_code == 200
        r_login_blocked = client.post(
            "/api/v1/auth/login",
            json={"email": "=evil@nexusai.local", "password": "ResetPass!2026"},
        )
        assert r_login_blocked.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_audit_logs_csv_export_and_sqlite_backup(tmp_path: Path):
    client, SessionLocal, adm, _anl, _vwr = _setup_file_db_client(tmp_path)
    try:
        # Trigger audited events
        r_u = client.post(
            "/api/v1/admin/users",
            headers=adm,
            json={"email": "audit@nexusai.local", "full_name": "Audit Target", "password": "Password!2026", "role": "VIEWER"},
        )
        assert r_u.status_code == 201

        # Seed a formula-injection audit detail to verify CSV neutralization
        with SessionLocal() as db:
            db.add(
                AuditLog(
                    actor_id="adm-1",
                    actor_email="admin@nexusai.local",
                    actor_role="ADMIN",
                    action="report.exported",
                    target_type="report",
                    target_id="=SUM(1,2)",
                    details_json={"title": "+Danger"},
                    status="success",
                )
            )
            db.commit()

        # Searchable audit logs
        r_logs = client.get("/api/v1/admin/audit-logs?action=user.created", headers=adm)
        assert r_logs.status_code == 200
        assert len(r_logs.json()) == 1
        assert r_logs.json()[0]["action"] == "user.created"

        # Formula-safe CSV export
        r_csv = client.get("/api/v1/admin/audit-logs/export", headers=adm)
        assert r_csv.status_code == 200
        assert "text/csv" in r_csv.headers["content-type"]
        assert "'=SUM(1,2)" in r_csv.text

        # Backup status + hot SQLite snapshot download
        r_stat = client.get("/api/v1/admin/backup/status", headers=adm)
        assert r_stat.status_code == 200
        assert r_stat.json()["dialect"] == "sqlite"
        assert r_stat.json()["sqlite_backup_supported"] is True

        r_bak = client.get("/api/v1/admin/backup/sqlite", headers=adm)
        assert r_bak.status_code == 200
        assert r_bak.headers["content-type"] == "application/x-sqlite3"
        assert "nexusai-backup-" in r_bak.headers["content-disposition"]
        assert r_bak.content.startswith(b"SQLite format 3\x00")

        # Verify backup download itself recorded in audit log
        r_bak_log = client.get("/api/v1/admin/audit-logs?action=backup.downloaded", headers=adm)
        assert r_bak_log.status_code == 200
        assert len(r_bak_log.json()) == 1
    finally:
        app.dependency_overrides.clear()
