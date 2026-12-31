from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class DocumentMetadata(BaseModel):
    doc_id: str
    filename: str
    file_type: str  # PDF, CSV, JSON, TXT
    file_size_bytes: int
    content_hash: str  # SHA-256 for duplicate detection
    total_chunks: int = 0
    total_pages_or_rows: Optional[int] = None
    status: str = "PROCESSED"  # UPLOADED, PROCESSING, PROCESSED, FAILED
    entity_association: Optional[str] = "Apex Global Technologies"
    document_class: str = "FINANCIAL_STATEMENT"  # FINANCIAL_STATEMENT, SUPPLIER_CONTRACT, LOGISTICS_REPORT, TRADE_DATA, RISK_REPORT
    created_at: str
    error_message: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class DocumentChunk(BaseModel):
    chunk_id: str
    doc_id: str
    filename: str
    chunk_index: int
    text: str
    page_or_row: str
    source_type: str
    entity_associated: Optional[str] = None
    entities_mentioned: List[str] = []
    company_id: Optional[str] = None
    metadata: Dict[str, Any] = {}
    embedding: Optional[List[float]] = None

    model_config = ConfigDict(from_attributes=True)


class DocumentUploadResponse(BaseModel):
    doc_id: str
    filename: str
    file_type: str
    content_hash: str
    total_chunks: int
    status: str
    sample_chunk: Optional[str] = None


class RetrievalQuery(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=50)
    filter_entity: Optional[str] = None
    filter_doc_type: Optional[str] = None
    company_id: Optional[str] = None
    min_score: float = Field(default=0.1, ge=0.0, le=1.0)
    use_hybrid: bool = True


class EvidenceSearchResult(BaseModel):
    evidence_id: str
    doc_id: str
    doc_name: str
    page_or_row: str
    text: str
    score: float
    source_type: str
    entity_associated: Optional[str]
    retrieval_type: str  # HYBRID, DENSE_VECTOR, KEYWORD_BM25
    confidence_tier: str  # HIGH, MODERATE, LOW


class ConnectorSyncRequest(BaseModel):
    target_entity: Optional[str] = "Apex Global Technologies"
    query_params: Dict[str, Any] = Field(default_factory=dict)


class ConnectorStatus(BaseModel):
    source_name: str
    endpoint_url: str
    is_available: bool
    is_demo_fallback: bool
    last_synced_at: Optional[str] = None
    records_synced: int = 0
    status_message: str
