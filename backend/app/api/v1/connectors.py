from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Body
from backend.app.models.investigation import User
from backend.app.schemas.rag import ConnectorStatus, ConnectorSyncRequest
from backend.app.connectors.sources import CONNECTOR_REGISTRY
from backend.app.security.auth import UserRole, require_roles

router = APIRouter(prefix="/connectors", tags=["External Data Connectors"])


@router.get("/status", response_model=List[ConnectorStatus])
def get_connectors_status(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve operational status, availability, and sync timestamps for all external data connectors."""
    return [connector.get_status() for connector in CONNECTOR_REGISTRY.values()]


@router.post("/{source}/sync")
def sync_connector(
    source: str,
    payload: ConnectorSyncRequest = Body(default_factory=ConnectorSyncRequest),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Trigger data synchronization from an external data source (sec-edgar, un-comtrade, open-supply-hub, world-bank)."""
    norm_source = source.lower().strip()
    if norm_source not in CONNECTOR_REGISTRY:
        supported = list(CONNECTOR_REGISTRY.keys())
        raise HTTPException(
            status_code=404,
            detail=f"Connector '{source}' not recognized. Supported connectors: {', '.join(supported)}",
        )

    connector = CONNECTOR_REGISTRY[norm_source]
    records = connector.sync(
        target_entity=payload.target_entity or "Apex Global Technologies",
        params=payload.query_params,
    )

    return {
        "source": connector.name,
        "endpoint": connector.endpoint,
        "records_ingested": len(records),
        "synced_at": connector.last_synced_at,
        "is_demo_fallback": not connector.is_connected,
        "records": records,
    }
