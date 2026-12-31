import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.database import SessionLocal, init_db
from backend.app.core.llm_runtime import load_runtime_llm_config_from_db
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.auth import router as auth_router
from backend.app.api.v1.analytics import router as analytics_router
from backend.app.api.v1.investigations import router as investigations_router
from backend.app.api.v1.documents import router as documents_router
from backend.app.api.v1.connectors import router as connectors_router
from backend.app.api.v1.graph import router as graph_router
from backend.app.api.v1.scenarios import router as scenarios_router
from backend.app.api.v1.evaluation import router as evaluation_router
from backend.app.api.v1.jobs import router as jobs_router
from backend.app.api.v1.llm import router as llm_router
from backend.app.api.v1.data_sources import router as data_sources_router
from backend.app.api.v1.reports import router as reports_router
from backend.app.api.v1.admin import router as admin_router
from backend.app.api.v1.companies import router as companies_router
from backend.app.core.workspace import ensure_demo_company
from backend.app.security.middleware import SecurityAndObservabilityMiddleware

if settings.ENVIRONMENT.lower() == "production" and settings.SECRET_KEY.startswith(
    ("nexusai-development", "replace-with")
):
    logging.getLogger("nexusai.security").warning(
        "SECURITY WARNING: ENVIRONMENT=production is using a default placeholder SECRET_KEY. Set a strong 32+ char key."
    )

# Initialize database schema upon application startup
init_db()

# Hydrate persisted runtime LLM preferences (if saved in DB)
try:
    with SessionLocal() as _db:
        load_runtime_llm_config_from_db(_db)
except Exception:
    pass

# Populate default RAG knowledge corpus from synthetic datasets
try:
    import backend.app.rag.init_rag  # noqa: F401
except Exception:
    pass

# Idempotently seed flagship demo workspace, investigation & scenario snapshots on fresh Demo Mode DB
try:
    with SessionLocal() as _demo_db:
        ensure_demo_company(_demo_db)
    from backend.app.core.seed_demo import seed_demo_data_if_empty
    seed_demo_data_if_empty()
except Exception:
    pass

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Multi-Agent Financial & Supply Chain Risk Intelligence Platform",
)

# Security, Rate Limiting & Observability Middleware
app.add_middleware(SecurityAndObservabilityMiddleware)

# Restricted CORS Configuration (supports comma-separated CORS_ORIGINS env var or ALLOWED_ORIGINS list)
_cors_origins = (
    [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
    if settings.CORS_ORIGINS
    else settings.ALLOWED_ORIGINS
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Company-Id"],
)

# Include Routers
app.include_router(health_router, prefix=settings.API_V1_STR, tags=["Health"])
app.include_router(auth_router, prefix=settings.API_V1_STR, tags=["Authentication & RBAC"])
app.include_router(analytics_router, prefix=settings.API_V1_STR, tags=["Deterministic Analytics"])
app.include_router(investigations_router, prefix=settings.API_V1_STR, tags=["Multi-Agent Investigations"])
app.include_router(documents_router, prefix=settings.API_V1_STR, tags=["RAG & Documents"])
app.include_router(connectors_router, prefix=settings.API_V1_STR, tags=["External Data Connectors"])
app.include_router(graph_router, prefix=settings.API_V1_STR, tags=["Knowledge Graph"])
app.include_router(scenarios_router, prefix=settings.API_V1_STR, tags=["Scenario Intelligence"])
app.include_router(evaluation_router, prefix=settings.API_V1_STR, tags=["Evaluation & Benchmarks"])
app.include_router(jobs_router, prefix=settings.API_V1_STR, tags=["Background Jobs"])
app.include_router(llm_router, prefix=settings.API_V1_STR, tags=["LLM Runtime & Streaming"])
app.include_router(data_sources_router, prefix=settings.API_V1_STR, tags=["Data Source Ingestion"])
app.include_router(reports_router, prefix=settings.API_V1_STR, tags=["Report Exports"])
app.include_router(admin_router, prefix=settings.API_V1_STR, tags=["Admin Governance & Audit"])
app.include_router(companies_router, prefix=settings.API_V1_STR, tags=["Company Workspaces"])


@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.PROJECT_NAME} API",
        "docs_url": "/docs",
        "version": settings.VERSION,
        "mode": "demo" if settings.NEXUS_DEMO_MODE else "production",
    }
