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
    environment: str
    services: Dict[str, ServiceStatus]
