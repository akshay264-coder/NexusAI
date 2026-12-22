import threading
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.investigation import RuntimeSetting

LLM_CONFIG_SETTING_KEY = "llm_config"

VALID_MODES = ("demo", "ollama", "cloud")
VALID_CLOUD_PROVIDERS = ("gemini", "openai", "groq", "anthropic")

CLOUD_PROVIDER_METADATA: Dict[str, Dict[str, Any]] = {
    "gemini": {
        "label": "Google Gemini",
        "env_var": "GEMINI_API_KEY",
        "default_model": "gemini-2.0-flash",
        "models": ["gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-pro"],
    },
    "openai": {
        "label": "OpenAI",
        "env_var": "OPENAI_API_KEY",
        "default_model": "gpt-4o-mini",
        "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini"],
    },
    "groq": {
        "label": "Groq",
        "env_var": "GROQ_API_KEY",
        "default_model": "llama-3.1-8b-instant",
        "models": ["llama-3.1-8b-instant", "llama-3.3-70b-versatile", "mixtral-8x7b-32768"],
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "env_var": "ANTHROPIC_API_KEY",
        "default_model": "claude-3-5-sonnet-latest",
        "models": ["claude-3-5-sonnet-latest", "claude-3-haiku-20240307"],
    },
}

RECOMMENDED_OLLAMA_MODELS: List[str] = [
    "qwen2.5:1.5b",
    "llama3.2:1b",
    "llama3.2:3b",
    "phi3:mini",
]

_lock = threading.Lock()


def _infer_initial_mode() -> str:
    raw_mode = (settings.LLM_MODE or "").strip().lower()
    if raw_mode in VALID_MODES:
        if raw_mode == "demo" and settings.DEFAULT_LLM_PROVIDER.lower() == "ollama" and not settings.NEXUS_DEMO_MODE:
            return "ollama"
        if raw_mode == "demo" and settings.DEFAULT_LLM_PROVIDER.lower() in VALID_CLOUD_PROVIDERS and not settings.NEXUS_DEMO_MODE:
            return "cloud"
        return raw_mode
    provider = (settings.DEFAULT_LLM_PROVIDER or "demo").strip().lower()
    if provider == "ollama":
        return "ollama"
    if provider in VALID_CLOUD_PROVIDERS:
        return "cloud"
    return "demo"


def _infer_initial_cloud_provider() -> str:
    raw_def = (settings.DEFAULT_LLM_PROVIDER or "").strip().lower()
    if raw_def in VALID_CLOUD_PROVIDERS:
        return raw_def
    raw_cloud = (settings.CLOUD_PROVIDER or "gemini").strip().lower()
    return raw_cloud if raw_cloud in VALID_CLOUD_PROVIDERS else "gemini"


def _default_state() -> Dict[str, Any]:
    cloud_provider = _infer_initial_cloud_provider()
    cloud_model = settings.CLOUD_MODEL or CLOUD_PROVIDER_METADATA[cloud_provider]["default_model"]
    return {
        "mode": _infer_initial_mode(),
        "ollama_base_url": (settings.OLLAMA_BASE_URL or "http://localhost:11434").rstrip("/"),
        "ollama_model": settings.OLLAMA_MODEL or "qwen2.5:1.5b",
        "cloud_provider": cloud_provider,
        "cloud_model": cloud_model,
        "allow_fallback": bool(settings.ALLOW_LIVE_FALLBACK_TO_DEMO),
    }


_runtime_state: Dict[str, Any] = _default_state()


def get_cloud_api_key(provider: str) -> Optional[str]:
    key_map = {
        "gemini": settings.GEMINI_API_KEY,
        "openai": settings.OPENAI_API_KEY,
        "groq": settings.GROQ_API_KEY,
        "anthropic": settings.ANTHROPIC_API_KEY,
    }
    val = key_map.get(provider.lower())
    return val.strip() if isinstance(val, str) and val.strip() else None


def is_cloud_key_configured(provider: str) -> bool:
    return get_cloud_api_key(provider) is not None


def _sync_global_settings(state: Dict[str, Any]) -> None:
    mode = state["mode"]
    settings.LLM_MODE = mode
    settings.OLLAMA_BASE_URL = state["ollama_base_url"]
    settings.OLLAMA_MODEL = state["ollama_model"]
    settings.CLOUD_PROVIDER = state["cloud_provider"]
    settings.CLOUD_MODEL = state["cloud_model"]
    settings.ALLOW_LIVE_FALLBACK_TO_DEMO = bool(state["allow_fallback"])
    if mode == "demo":
        settings.NEXUS_DEMO_MODE = True
        settings.DEFAULT_LLM_PROVIDER = "demo"
    elif mode == "ollama":
        settings.NEXUS_DEMO_MODE = False
        settings.DEFAULT_LLM_PROVIDER = "ollama"
    else:
        settings.NEXUS_DEMO_MODE = False
        settings.DEFAULT_LLM_PROVIDER = state["cloud_provider"]


def get_runtime_llm_config() -> Dict[str, Any]:
    with _lock:
        return dict(_runtime_state)


def resolve_effective_provider_and_model(
    mode: Optional[str] = None,
    cloud_provider: Optional[str] = None,
    model: Optional[str] = None,
) -> tuple[str, str, str]:
    """Return (effective_mode, effective_provider, effective_model)."""
    state = get_runtime_llm_config()
    eff_mode = (mode or state["mode"]).strip().lower()
    if eff_mode not in VALID_MODES:
        eff_mode = "demo"

    if eff_mode == "demo":
        return "demo", "demo", "deterministic-rule-engine-v1"
    if eff_mode == "ollama":
        return "ollama", "ollama", (model or state["ollama_model"] or "qwen2.5:1.5b")

    eff_cloud = (cloud_provider or state["cloud_provider"]).strip().lower()
    if eff_cloud not in VALID_CLOUD_PROVIDERS:
        eff_cloud = "gemini"
    default_model = CLOUD_PROVIDER_METADATA[eff_cloud]["default_model"]
    return "cloud", eff_cloud, (model or state["cloud_model"] or default_model)


def load_runtime_llm_config_from_db(db: Session) -> Dict[str, Any]:
    """Load persisted runtime LLM preferences if present without exposing or storing secrets."""
    global _runtime_state
    try:
        rec = db.query(RuntimeSetting).filter(RuntimeSetting.key == LLM_CONFIG_SETTING_KEY).first()
        if rec and isinstance(rec.value, dict):
            with _lock:
                merged = _default_state()
                for field in ("mode", "ollama_base_url", "ollama_model", "cloud_provider", "cloud_model", "allow_fallback"):
                    if field in rec.value and rec.value[field] is not None:
                        merged[field] = rec.value[field]
                if merged["mode"] not in VALID_MODES:
                    merged["mode"] = "demo"
                if merged["cloud_provider"] not in VALID_CLOUD_PROVIDERS:
                    merged["cloud_provider"] = "gemini"
                merged["ollama_base_url"] = str(merged["ollama_base_url"]).rstrip("/")
                _runtime_state = merged
                _sync_global_settings(merged)
    except Exception:
        # Keep .env defaults if table not migrated yet during first boot
        pass
    return get_runtime_llm_config()


def update_runtime_llm_config(
    *,
    mode: Optional[str] = None,
    ollama_base_url: Optional[str] = None,
    ollama_model: Optional[str] = None,
    cloud_provider: Optional[str] = None,
    cloud_model: Optional[str] = None,
    allow_fallback: Optional[bool] = None,
    db: Optional[Session] = None,
    updated_by: Optional[str] = None,
) -> Dict[str, Any]:
    global _runtime_state
    with _lock:
        updated = dict(_runtime_state)

        if mode is not None:
            norm_mode = mode.strip().lower()
            if norm_mode not in VALID_MODES:
                raise ValueError(f"Unsupported LLM mode '{mode}'. Valid modes: {', '.join(VALID_MODES)}")
            updated["mode"] = norm_mode

        if ollama_base_url is not None:
            norm_url = ollama_base_url.strip().rstrip("/")
            if not (norm_url.startswith("http://") or norm_url.startswith("https://")):
                raise ValueError("OLLAMA_BASE_URL must start with http:// or https://")
            updated["ollama_base_url"] = norm_url

        if ollama_model is not None and ollama_model.strip():
            updated["ollama_model"] = ollama_model.strip()

        if cloud_provider is not None:
            norm_cp = cloud_provider.strip().lower()
            if norm_cp not in VALID_CLOUD_PROVIDERS:
                raise ValueError(
                    f"Unsupported cloud provider '{cloud_provider}'. Valid: {', '.join(VALID_CLOUD_PROVIDERS)}"
                )
            prev_cp = updated["cloud_provider"]
            updated["cloud_provider"] = norm_cp
            if cloud_model is None and norm_cp != prev_cp:
                updated["cloud_model"] = CLOUD_PROVIDER_METADATA[norm_cp]["default_model"]

        if cloud_model is not None and cloud_model.strip():
            updated["cloud_model"] = cloud_model.strip()

        if allow_fallback is not None:
            updated["allow_fallback"] = bool(allow_fallback)

        _runtime_state = updated
        _sync_global_settings(updated)

    if db is not None:
        try:
            rec = db.query(RuntimeSetting).filter(RuntimeSetting.key == LLM_CONFIG_SETTING_KEY).first()
            if rec:
                rec.value = dict(updated)
                rec.updated_by = updated_by
            else:
                db.add(
                    RuntimeSetting(
                        key=LLM_CONFIG_SETTING_KEY,
                        value=dict(updated),
                        updated_by=updated_by,
                    )
                )
            db.commit()
        except Exception:
            db.rollback()

    return get_runtime_llm_config()


def reset_runtime_llm_config_to_env() -> Dict[str, Any]:
    global _runtime_state
    with _lock:
        _runtime_state = _default_state()
        _sync_global_settings(_runtime_state)
        return dict(_runtime_state)


def probe_ollama(base_url: Optional[str] = None, timeout: float = 1.5) -> Dict[str, Any]:
    """Ping Ollama /api/tags cleanly with a short timeout; never hang or raise."""
    url = (base_url or get_runtime_llm_config()["ollama_base_url"]).rstrip("/")
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            res = client.get(f"{url}/api/tags")
        if res.status_code == 200:
            data = res.json() if res.content else {}
            models = [m.get("name") for m in data.get("models", []) if isinstance(m, dict) and m.get("name")]
            return {
                "reachable": True,
                "status": "healthy",
                "base_url": url,
                "models": models,
                "recommended_models": RECOMMENDED_OLLAMA_MODELS,
                "error": None,
                "details": (
                    f"Connected to Ollama ({len(models)} installed model(s))."
                    if models
                    else "Connected to Ollama (no models pulled yet; run e.g. 'ollama pull qwen2.5:1.5b')."
                ),
            }
        return {
            "reachable": False,
            "status": "unreachable",
            "base_url": url,
            "models": [],
            "recommended_models": RECOMMENDED_OLLAMA_MODELS,
            "error": f"HTTP {res.status_code} from {url}/api/tags",
            "details": f"Ollama returned HTTP {res.status_code} at {url}.",
        }
    except Exception as exc:
        return {
            "reachable": False,
            "status": "unreachable",
            "base_url": url,
            "models": [],
            "recommended_models": RECOMMENDED_OLLAMA_MODELS,
            "error": type(exc).__name__,
            "details": f"Ollama unreachable at {url} (start Ollama or switch mode).",
        }


def build_llm_status_snapshot(probe_ollama_live: bool = True) -> Dict[str, Any]:
    state = get_runtime_llm_config()
    eff_mode, eff_provider, eff_model = resolve_effective_provider_and_model()

    ollama_info = (
        probe_ollama(state["ollama_base_url"])
        if probe_ollama_live
        else {
            "reachable": None,
            "status": "unknown",
            "base_url": state["ollama_base_url"],
            "models": [],
            "recommended_models": RECOMMENDED_OLLAMA_MODELS,
            "error": None,
            "details": "Ollama probe skipped.",
        }
    )

    cloud_providers_status: Dict[str, Dict[str, Any]] = {}
    any_cloud_configured = False
    for cp, meta in CLOUD_PROVIDER_METADATA.items():
        configured = is_cloud_key_configured(cp)
        if configured:
            any_cloud_configured = True
        cloud_providers_status[cp] = {
            "provider": cp,
            "label": meta["label"],
            "env_var": meta["env_var"],
            "configured": configured,
            "status": "configured" if configured else "missing_key",
            "default_model": meta["default_model"],
            "models": meta["models"],
        }

    active_cp_status = cloud_providers_status[state["cloud_provider"]]
    if eff_mode == "demo":
        active_status = "healthy"
        active_details = "Deterministic Demo Mode active (zero external API calls; simulated word-by-word streaming)."
    elif eff_mode == "ollama":
        active_status = ollama_info["status"]
        active_details = ollama_info["details"]
    else:
        active_status = active_cp_status["status"]
        active_details = (
            f"{active_cp_status['label']} key configured ({eff_model})."
            if active_cp_status["configured"]
            else f"{active_cp_status['env_var']} is not set in environment."
        )

    return {
        "mode": state["mode"],
        "effective_provider": eff_provider,
        "effective_model": eff_model,
        "status": active_status,
        "details": active_details,
        "allow_fallback": state["allow_fallback"],
        "ollama_base_url": state["ollama_base_url"],
        "ollama_model": state["ollama_model"],
        "cloud_provider": state["cloud_provider"],
        "cloud_model": state["cloud_model"],
        "providers": {
            "demo": {
                "status": "healthy",
                "configured": True,
                "reachable": True,
                "models": ["deterministic-rule-engine-v1"],
                "details": "Deterministic grounded synthesis (no API key required).",
            },
            "ollama": ollama_info,
            "cloud": {
                "status": "configured" if any_cloud_configured else "missing_key",
                "any_configured": any_cloud_configured,
                "active_provider": state["cloud_provider"],
                "providers": cloud_providers_status,
            },
        },
    }
