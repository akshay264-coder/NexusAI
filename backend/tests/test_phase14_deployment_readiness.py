import pytest
from fastapi.testclient import TestClient

from backend.app.connectors.sources import CONNECTOR_REGISTRY
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal
from backend.app.main import app
from backend.app.models.investigation import AuditLog, User
from backend.app.security.auth import UserRole, create_access_token, hash_password


def _make_user(db, email: str, role: str) -> User:
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        existing.role = role
        existing.is_active = True
        db.commit()
        db.refresh(existing)
        return existing
    u = User(
        email=email,
        full_name=f"Test {role}",
        hashed_password=hash_password("StrongPass123!"),
        role=role,
        is_active=True,
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def test_demo_login_mode_gate_and_rbac(monkeypatch):
    client = TestClient(app)

    # Enabled in Demo Mode -> issues non-admin ANALYST session
    monkeypatch.setattr(settings, "NEXUS_DEMO_MODE", True)
    bs = client.get("/api/v1/auth/bootstrap-status")
    assert bs.status_code == 200
    assert bs.json()["demo_login_enabled"] is True

    res = client.post("/api/v1/auth/demo-login")
    assert res.status_code == 200
    body = res.json()
    assert body["user"]["email"] == "demo@nexusai.local"
    assert body["user"]["role"] == "ANALYST"
    token = body["access_token"]

    # Demo ANALYST cannot access ADMIN governance endpoints
    adm = client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {token}"})
    assert adm.status_code == 403

    # Disabled outside Demo Mode -> fails closed with 403
    monkeypatch.setattr(settings, "NEXUS_DEMO_MODE", False)
    bs_off = client.get("/api/v1/auth/bootstrap-status")
    assert bs_off.status_code == 200
    assert bs_off.json()["demo_login_enabled"] is False
    assert client.post("/api/v1/auth/demo-login").status_code == 403


def test_legacy_role_patch_guardrails_and_audit_log():
    client = TestClient(app)
    db = SessionLocal()
    try:
        # Ensure we know exact active admin state in this test DB
        admin1 = _make_user(db, "p14-admin1@nexusai.local", UserRole.ADMIN.value)
        admin2 = _make_user(db, "p14-admin2@nexusai.local", UserRole.ADMIN.value)
        other_admins = (
            db.query(User)
            .filter(
                User.role == UserRole.ADMIN.value,
                User.is_active.is_(True),
                User.id.notin_([admin1.id, admin2.id]),
            )
            .all()
        )
        # Self-demotion must always fail with 400
        tok1, _, _ = create_access_token(admin1)
        r_self = client.patch(
            f"/api/v1/auth/users/{admin1.id}/role",
            json={"role": "VIEWER"},
            headers={"Authorization": f"Bearer {tok1}"},
        )
        assert r_self.status_code == 400
        assert "own ADMIN role" in r_self.json()["detail"]

        # Valid role change by admin1 on admin2 succeeds and records audit log
        r_ok = client.patch(
            f"/api/v1/auth/users/{admin2.id}/role",
            json={"role": "ANALYST"},
            headers={"Authorization": f"Bearer {tok1}"},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["role"] == "ANALYST"

        audit = (
            db.query(AuditLog)
            .filter(AuditLog.action == "user.updated", AuditLog.target_id == admin2.id)
            .order_by(AuditLog.timestamp.desc())
            .first()
        )
        assert audit is not None
        assert audit.details_json["updated"]["role"] == "ANALYST"

        # Verify last-active-admin guard when only admin1 is active ADMIN
        if not other_admins:
            r_last = client.patch(
                f"/api/v1/auth/users/{admin1.id}/role",
                json={"role": "ANALYST"},
                headers={"Authorization": f"Bearer {tok1}"},
            )
            assert r_last.status_code == 400
    finally:
        # Clean up test users
        for email in ("p14-admin1@nexusai.local", "p14-admin2@nexusai.local"):
            u = db.query(User).filter(User.email == email).first()
            if u:
                db.delete(u)
        db.commit()
        db.close()


def test_connectors_curated_snapshot_labels_and_sec_cik(monkeypatch):
    monkeypatch.setattr(settings, "NEXUS_DEMO_MODE", True)
    sec = CONNECTOR_REGISTRY["sec-edgar"]
    sec_records = sec.sync("Apex Global Technologies")
    assert len(sec_records) >= 2
    for rec in sec_records:
        assert "0001018724" in rec["accession_number"]
        assert "0001018724" in rec["provenance"]
        assert "0001889201" not in rec["provenance"]
        assert "Curated Archival Snapshot" in rec["source"]
    assert "curated archival snapshot" in sec.get_status().status_message.lower()

    for key in ("un-comtrade", "open-supply-hub", "world-bank"):
        conn = CONNECTOR_REGISTRY[key]
        conn.sync("TestEntity")
        st = conn.get_status()
        assert st.is_demo_fallback is True
        assert "curated archival snapshot" in st.status_message.lower()


def test_pdf_export_handles_unicode_and_long_unbroken_tokens():
    client = TestClient(app)
    db = SessionLocal()
    try:
        user = _make_user(db, "p14-pdf@nexusai.local", UserRole.ANALYST.value)
        tok, _, _ = create_access_token(user)
        long_token = "https://example.com/" + ("a" * 180)
        res = client.post(
            "/api/v1/reports/export",
            json={
                "format": "pdf",
                "title": "Supply Risk Brief — Q4 → Q1 “Audit”",
                "narrative_text": f"Exposure summary • item one — check link: {long_token}\nSecond line © 2026",
            },
            headers={"Authorization": f"Bearer {tok}"},
        )
        assert res.status_code == 200
        assert res.headers["content-type"] == "application/pdf"
        assert res.content.startswith(b"%PDF-")
        assert len(res.content) > 500
    finally:
        u = db.query(User).filter(User.email == "p14-pdf@nexusai.local").first()
        if u:
            db.delete(u)
        db.commit()
        db.close()
