from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from pydantic import BaseModel
from backend.app.schemas.rag import ConnectorStatus


def get_utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class BaseConnector:
    """Base class for official public data connectors with rate limiting and fallback modes."""

    def __init__(self, name: str, endpoint: str):
        self.name = name
        self.endpoint = endpoint
        self.last_synced_at: Optional[str] = None
        self.records_synced = 0
        self.is_connected = False

    def sync(self, target_entity: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def get_status(self) -> ConnectorStatus:
        raise NotImplementedError
