from typing import Dict, Any, Optional
from pydantic import BaseModel


class ServiceStatus(BaseModel):
    status: str
    details: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    project: str
    version: str
    demo_mode: bool
    demo_ready: bool = True
    db_ok: bool = True
    alembic_revision: Optional[str] = None
    llm_mode: str = "demo"
    environment: str
    services: Dict[str, ServiceStatus]
