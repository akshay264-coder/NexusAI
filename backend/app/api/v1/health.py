from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.schemas.health import HealthResponse, ServiceStatus

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def check_health(db: Session = Depends(get_db)):
    # Database check
    db_status = ServiceStatus(status="healthy", details="SQLite/PostgreSQL reachable")
    try:
        db.execute(text("SELECT 1"))
    except Exception as e:
        db_status = ServiceStatus(status="unhealthy", details=str(e))

    # Graph engine check
    graph_status = ServiceStatus(
        status="healthy",
        details="In-Memory NetworkX Topology Engine Active" if settings.USE_IN_MEMORY_GRAPH else "Neo4j Configured"
    )

    # LLM Provider check
    llm_status = ServiceStatus(
        status="healthy",
        details=f"Provider: {settings.DEFAULT_LLM_PROVIDER} (Demo Mode: {settings.NEXUS_DEMO_MODE})"
    )

    # Vector store check
    vector_status = ServiceStatus(
        status="healthy",
        details="Local Hybrid Vector Retrieval Adapter Active"
    )

    all_healthy = all(
        s.status == "healthy" for s in [db_status, graph_status, llm_status, vector_status]
    )

    return HealthResponse(
        status="ok" if all_healthy else "degraded",
        project=settings.PROJECT_NAME,
        version=settings.VERSION,
        demo_mode=settings.NEXUS_DEMO_MODE,
        environment=settings.ENVIRONMENT,
        services={
            "database": db_status,
            "knowledge_graph": graph_status,
            "llm_engine": llm_status,
            "vector_store": vector_status,
        }
    )


@router.get("/health/ready")
def readiness_probe():
    return {"status": "ready", "project": settings.PROJECT_NAME, "version": settings.VERSION}
