from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.llm_provider import LLMProvider
from backend.app.core.llm_runtime import get_runtime_llm_config
from backend.app.rag.retriever import default_retriever
from backend.app.schemas.health import HealthResponse, ServiceStatus

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def check_health(db: Session = Depends(get_db)):
    # 1. Database reachability
    db_status = ServiceStatus(status="healthy", details="SQLite/PostgreSQL reachable")
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = ServiceStatus(status="unhealthy", details=str(e))

    # 2. Knowledge Graph check
    graph_status = ServiceStatus(
        status="healthy",
        details="In-Memory NetworkX Topology Engine Active" if settings.USE_IN_MEMORY_GRAPH else "Neo4j Configured",
    )

    # 3. LLM Provider accuracy check (do NOT mark unconfigured live provider healthy)
    llm_probe = LLMProvider().check_health()
    llm_status = ServiceStatus(
        status=llm_probe["status"],
        details=llm_probe["details"],
    )

    # 4. Vector Retrieval check
    vector_status = ServiceStatus(
        status="healthy",
        details=(
            f"Qdrant configured ({len(default_retriever.chunks)} indexed chunks)"
            if default_retriever.is_qdrant_connected
            else f"Local Hybrid Vector Fallback ({len(default_retriever.chunks)} indexed chunks)"
        ),
    )

    all_ok = db_status.status == "healthy" and llm_status.status in {"healthy", "configured"}
    llm_cfg = get_runtime_llm_config()
    return HealthResponse(
        status="ok" if all_ok else "degraded",
        project=settings.PROJECT_NAME,
        version=settings.VERSION,
        demo_mode=(llm_cfg["mode"] == "demo"),
        environment=settings.ENVIRONMENT,
        services={
            "database": db_status,
            "knowledge_graph": graph_status,
            "llm_engine": llm_status,
            "vector_store": vector_status,
        },
    )


@router.get("/health/live")
def liveness_probe():
    return {"status": "alive", "project": settings.PROJECT_NAME}


@router.get("/health/ready")
def readiness_probe():
    return {"status": "ready", "project": settings.PROJECT_NAME, "version": settings.VERSION}
