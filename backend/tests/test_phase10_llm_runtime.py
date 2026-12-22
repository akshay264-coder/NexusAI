import asyncio
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app.core.config import settings
from backend.app.core.database import Base, get_db
from backend.app.core.llm_provider import LLMProvider
from backend.app.core.llm_runtime import reset_runtime_llm_config_to_env
from backend.app.main import app
from backend.app.models.investigation import RuntimeSetting


@pytest.fixture()
def llm_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "llm_runtime_test.db"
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

    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS_PER_MINUTE", 2000)
    monkeypatch.setattr(settings, "LLM_MODE", "demo")
    monkeypatch.setattr(settings, "NEXUS_DEMO_MODE", True)
    monkeypatch.setattr(settings, "DEFAULT_LLM_PROVIDER", "demo")
    monkeypatch.setattr(settings, "ALLOW_LIVE_FALLBACK_TO_DEMO", False)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(settings, "OPENAI_API_KEY", None)
    monkeypatch.setattr(settings, "GROQ_API_KEY", None)
    reset_runtime_llm_config_to_env()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield {"client": client, "session_factory": TestingSession}
    app.dependency_overrides.clear()
    reset_runtime_llm_config_to_env()


def _register_and_login(client: TestClient, email: str, role: str) -> dict:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": f"Test {role}",
            "password": "StrongPassword!123",
            "requested_role": role,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _parse_sse_lines(raw_text: str) -> list[dict]:
    events = []
    for line in raw_text.splitlines():
        if line.startswith("data:"):
            payload = line[5:].strip()
            if payload:
                events.append(json.loads(payload))
    return events


def test_llm_config_get_hides_secrets_and_enforces_rbac(llm_env, monkeypatch: pytest.MonkeyPatch):
    client: TestClient = llm_env["client"]
    secret_val = "sk-test-secret-should-never-leak-123456"
    monkeypatch.setattr(settings, "GEMINI_API_KEY", secret_val)

    # Public GET returns boolean configured flag without leaking secret value
    res = client.get("/api/v1/llm/config?probe=false")
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "demo"
    assert body["providers"]["cloud"]["providers"]["gemini"]["configured"] is True
    assert secret_val not in res.text

    # Unauthenticated mutation rejected
    assert client.put("/api/v1/llm/config", json={"mode": "cloud"}).status_code == 401

    admin_hdr = _register_and_login(client, "admin@llm.local", "ADMIN")
    viewer_hdr = _register_and_login(client, "viewer@llm.local", "VIEWER")

    # VIEWER cannot mutate LLM runtime config
    assert client.post("/api/v1/llm/config", headers=viewer_hdr, json={"mode": "cloud"}).status_code == 403

    # Invalid mode / URL validation
    assert client.put("/api/v1/llm/config", headers=admin_hdr, json={"mode": "unknown"}).status_code == 422
    assert (
        client.put("/api/v1/llm/config", headers=admin_hdr, json={"ollama_base_url": "ftp://bad"}).status_code == 422
    )

    # ADMIN switches live to cloud (gemini) and preference persists in runtime_settings table
    upd = client.put(
        "/api/v1/llm/config",
        headers=admin_hdr,
        json={"mode": "cloud", "cloud_provider": "gemini", "cloud_model": "gemini-2.0-flash"},
    )
    assert upd.status_code == 200
    assert upd.json()["mode"] == "cloud"
    assert upd.json()["effective_provider"] == "gemini"
    assert upd.json()["effective_model"] == "gemini-2.0-flash"

    health = client.get("/api/v1/health").json()
    assert health["demo_mode"] is False

    db = llm_env["session_factory"]()
    try:
        saved = db.query(RuntimeSetting).filter(RuntimeSetting.key == "llm_config").first()
        assert saved is not None
        assert saved.value["mode"] == "cloud"
        assert saved.value["cloud_provider"] == "gemini"
        assert secret_val not in json.dumps(saved.value)
    finally:
        db.close()

    # Switch cleanly back to demo
    back = client.post("/api/v1/llm/config", headers=admin_hdr, json={"mode": "demo"})
    assert back.status_code == 200
    assert back.json()["mode"] == "demo"
    assert client.get("/api/v1/health").json()["demo_mode"] is True


def test_llm_sse_stream_demo_and_fallback(llm_env):
    client: TestClient = llm_env["client"]
    hdr = _register_and_login(client, "analyst@llm.local", "ADMIN")

    # 1. Demo mode word-by-word SSE streaming
    with client.stream(
        "POST",
        "/api/v1/llm/stream",
        headers=hdr,
        json={"prompt": "Summarize SUP-001 45-day disruption risk."},
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")
        raw = resp.read().decode("utf-8")

    events = _parse_sse_lines(raw)
    token_events = [e for e in events if "token" in e]
    assert len(token_events) > 5
    assert events[-1]["done"] is True
    combined = "".join(e["token"] for e in token_events)
    assert "SUP-001" in combined
    assert "Pacific Silicon Foundry" in combined

    # 2. Cloud mode with missing key & allow_fallback=False emits structured error event
    with client.stream(
        "POST",
        "/api/v1/llm/stream",
        headers=hdr,
        json={
            "prompt": "Test missing key error",
            "mode": "cloud",
            "cloud_provider": "groq",
            "allow_fallback": False,
        },
    ) as err_resp:
        assert err_resp.status_code == 200
        err_events = _parse_sse_lines(err_resp.read().decode("utf-8"))

    assert any("error" in e for e in err_events)
    assert err_events[-1]["done"] is True
    assert err_events[-1].get("error") is True

    # 3. Cloud mode with missing key & allow_fallback=True falls back explicitly to Demo stream
    with client.stream(
        "POST",
        "/api/v1/llm/stream",
        headers=hdr,
        json={
            "prompt": "Fallback test query",
            "mode": "cloud",
            "cloud_provider": "openai",
            "allow_fallback": True,
        },
    ) as fb_resp:
        assert fb_resp.status_code == 200
        fb_events = _parse_sse_lines(fb_resp.read().decode("utf-8"))

    meta_events = [e["meta"] for e in fb_events if "meta" in e]
    assert any(m.get("fallback_used") is True for m in meta_events)
    assert any("token" in e for e in fb_events)
    assert fb_events[-1]["done"] is True


def test_llm_stream_cancellation_and_mocked_provider_streams():
    # Verify cancellation stops simulated streaming immediately
    calls = 0

    async def _run_cancel():
        nonlocal calls
        provider = LLMProvider(provider="demo")
        collected = []

        async def _cancel_after_three():
            nonlocal calls
            calls += 1
            return calls > 3

        async for evt in provider.stream_generate(
            prompt="One two three four five six seven eight nine ten",
            cancel_check=_cancel_after_three,
            demo_delay_seconds=0.0,
        ):
            if "token" in evt:
                collected.append(evt["token"])
        return collected

    tokens = asyncio.run(_run_cancel())
    assert len(tokens) < 5

    # Verify Ollama stream parser yields exact tokens without touching network
    async def _fake_ollama_stream(*args, **kwargs):
        yield "Supply "
        yield "chain "
        yield "risk."

    async def _run_ollama_mock():
        provider = LLMProvider(provider="ollama", model="qwen2.5:1.5b", allow_fallback=False)
        with patch.object(provider, "_stream_ollama", side_effect=_fake_ollama_stream):
            evts = [e async for e in provider.stream_generate("Test")]
        return evts

    evts = asyncio.run(_run_ollama_mock())
    assert "".join(e["token"] for e in evts if "token" in e) == "Supply chain risk."
    assert evts[-1]["done"] is True
    assert evts[-1]["provider"] == "ollama"
