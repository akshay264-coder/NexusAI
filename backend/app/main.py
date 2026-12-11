from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.database import init_db
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.analytics import router as analytics_router
from backend.app.api.v1.investigations import router as investigations_router
from backend.app.api.v1.documents import router as documents_router
from backend.app.api.v1.connectors import router as connectors_router
from backend.app.api.v1.graph import router as graph_router
from backend.app.api.v1.scenarios import router as scenarios_router
from backend.app.api.v1.evaluation import router as evaluation_router

# Initialize database schema upon application startup
init_db()

# Populate default RAG knowledge corpus from synthetic datasets
try:
    import backend.app.rag.init_rag  # noqa: F401
except Exception:
    pass

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Multi-Agent Financial & Supply Chain Risk Intelligence Platform",
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(health_router, prefix=settings.API_V1_STR, tags=["Health"])
app.include_router(analytics_router, prefix=settings.API_V1_STR, tags=["Deterministic Analytics"])
app.include_router(investigations_router, prefix=settings.API_V1_STR, tags=["Multi-Agent Investigations"])
app.include_router(documents_router, prefix=settings.API_V1_STR, tags=["RAG & Documents"])
app.include_router(connectors_router, prefix=settings.API_V1_STR, tags=["External Data Connectors"])
app.include_router(graph_router, prefix=settings.API_V1_STR, tags=["Knowledge Graph"])
app.include_router(scenarios_router, prefix=settings.API_V1_STR, tags=["Scenario Intelligence"])
app.include_router(evaluation_router, prefix=settings.API_V1_STR, tags=["Evaluation & Benchmarks"])


@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.PROJECT_NAME} API",
        "docs_url": "/docs",
        "version": settings.VERSION,
        "mode": "demo" if settings.NEXUS_DEMO_MODE else "production"
    }
