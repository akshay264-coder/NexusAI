from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class NodeType(str, Enum):
    COMPANY = "Company"
    SUPPLIER = "Supplier"
    FACILITY = "Facility"
    PRODUCT = "Product"
    COMPONENT = "Component"
    MATERIAL = "Material"
    COUNTRY = "Country"
    PORT = "Port"
    FINANCIAL_METRIC = "FinancialMetric"
    INVENTORY_ITEM = "InventoryItem"
    RISK = "Risk"
    EVENT = "Event"
    DOCUMENT = "Document"
    SCENARIO = "Scenario"


class RelationshipType(str, Enum):
    SUPPLIES = "SUPPLIES"
    PRODUCES = "PRODUCES"
    LOCATED_IN = "LOCATED_IN"
    DEPENDS_ON = "DEPENDS_ON"
    USES_COMPONENT = "USES_COMPONENT"
    STORED_AT = "STORED_AT"
    SHIPS_THROUGH = "SHIPS_THROUGH"
    EXPOSED_TO = "EXPOSED_TO"
    AFFECTS = "AFFECTS"
    CAUSES = "CAUSES"
    SUPPORTS = "SUPPORTS"
    DERIVED_FROM = "DERIVED_FROM"
    MITIGATES = "MITIGATES"


class ProvenanceType(str, Enum):
    SOURCE_SUPPORTED = "SOURCE_SUPPORTED"
    CALCULATED = "CALCULATED"
    INFERRED = "INFERRED"
    ASSUMED = "ASSUMED"


class EdgeProvenance(BaseModel):
    provenance_type: ProvenanceType
    evidence_id: Optional[str] = None
    source_doc_id: Optional[str] = None
    rag_chunk_id: Optional[str] = None
    connector_source: Optional[str] = None
    dataset_name: Optional[str] = None
    record_id: Optional[str] = None
    supporting_text: Optional[str] = None
    extraction_method: str = Field(min_length=1)
    observation_mode: str = Field(default="observed")  # observed, calculated, inferred, assumed
    timestamp: str = Field(default_factory=utc_now_iso)

    @field_validator("observation_mode")
    @classmethod
    def validate_observation_mode(cls, v: str) -> str:
        allowed = {"observed", "calculated", "inferred", "assumed"}
        if v not in allowed:
            raise ValueError(f"observation_mode must be one of {sorted(allowed)}")
        return v


class GraphNode(BaseModel):
    id: str = Field(min_length=1)
    canonical_id: str = Field(min_length=1)
    node_type: NodeType
    name: str = Field(min_length=1)
    aliases: List[str] = Field(default_factory=list)
    attributes: Dict[str, Any] = Field(default_factory=dict)
    source_ids: List[str] = Field(default_factory=list)
    created_at: str = Field(default_factory=utc_now_iso)
    updated_at: str = Field(default_factory=utc_now_iso)

    @field_validator("id", "canonical_id", "name")
    @classmethod
    def validate_non_blank(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Identifier and name fields must not be blank.")
        return v.strip()


class GraphEdge(BaseModel):
    id: str = Field(min_length=1)
    source_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    relationship_type: RelationshipType
    attributes: Dict[str, Any] = Field(default_factory=dict)
    evidence_ids: List[str] = Field(default_factory=list)
    provenance: EdgeProvenance
    confidence_score: float = Field(ge=0.0, le=1.0)
    created_at: str = Field(default_factory=utc_now_iso)

    @field_validator("id", "source_id", "target_id")
    @classmethod
    def validate_edge_ids(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Edge identifiers must not be blank.")
        return v.strip()

    @model_validator(mode="after")
    def validate_no_self_loop(self) -> "GraphEdge":
        if self.source_id == self.target_id:
            raise ValueError(f"Self-loop edge not permitted: {self.source_id} -> {self.target_id}")
        return self


class GraphStatistics(BaseModel):
    total_nodes: int
    total_edges: int
    node_counts_by_type: Dict[str, int] = Field(default_factory=dict)
    edge_counts_by_type: Dict[str, int] = Field(default_factory=dict)
    provenance_counts: Dict[str, int] = Field(default_factory=dict)
    connected_components: int = 0
    density: float = 0.0


class GraphTopology(BaseModel):
    schema_version: str = "1.0.0"
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    statistics: GraphStatistics
    persisted_at: Optional[str] = None


class GraphNodeDetail(BaseModel):
    node: GraphNode
    incoming_edges: List[GraphEdge] = Field(default_factory=list)
    outgoing_edges: List[GraphEdge] = Field(default_factory=list)
    neighbors: List[GraphNode] = Field(default_factory=list)


class GraphEdgeDetail(BaseModel):
    edge: GraphEdge
    source_node: GraphNode
    target_node: GraphNode


class SubgraphRequest(BaseModel):
    center_node_id: Optional[str] = None
    node_ids: Optional[List[str]] = None
    node_types: Optional[List[NodeType]] = None
    relationship_types: Optional[List[RelationshipType]] = None
    max_depth: int = Field(default=2, ge=1, le=6)
    limit: int = Field(default=100, ge=1, le=500)


class SubgraphResponse(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    truncated: bool = False


class TraversalRequest(BaseModel):
    start_entity_id: str = Field(min_length=1)
    target_entity_id: Optional[str] = None
    direction: str = Field(default="downstream")  # downstream | upstream | both
    max_depth: int = Field(default=6, ge=1, le=10)
    relationship_types: Optional[List[RelationshipType]] = None
    limit_paths: int = Field(default=25, ge=1, le=100)

    @field_validator("direction")
    @classmethod
    def validate_direction(cls, v: str) -> str:
        if v not in {"downstream", "upstream", "both"}:
            raise ValueError("direction must be 'downstream', 'upstream', or 'both'")
        return v


class TraversalPath(BaseModel):
    ordered_nodes: List[GraphNode]
    ordered_edges: List[GraphEdge]
    hop_count: int
    provenance_statuses: List[ProvenanceType]
    evidence_ids: List[str]
    min_confidence: float
    attributes: Dict[str, Any] = Field(default_factory=dict)


class TraversalResult(BaseModel):
    start_entity_id: str
    resolved_canonical_id: Optional[str] = None
    found: bool
    direction: str
    max_depth: int
    total_paths: int
    paths: List[TraversalPath] = Field(default_factory=list)
    reachable_nodes: List[GraphNode] = Field(default_factory=list)
    message: str


class EntityResolutionRequest(BaseModel):
    query: str = Field(min_length=1)
    expected_type: Optional[NodeType] = None
    external_id: Optional[str] = None
    fuzzy_threshold: float = Field(default=0.82, ge=0.5, le=1.0)


class EntityResolutionCandidate(BaseModel):
    canonical_id: str
    name: str
    node_type: NodeType
    score: float
    match_method: str


class EntityResolutionResult(BaseModel):
    query: str
    resolved: bool
    resolution_status: str  # RESOLVED, UNCERTAIN_MANUAL_REVIEW, UNRESOLVED
    canonical_id: Optional[str] = None
    canonical_name: Optional[str] = None
    node_type: Optional[NodeType] = None
    match_score: float = 0.0
    match_method: str = "NONE"
    reason: str
    candidates: List[EntityResolutionCandidate] = Field(default_factory=list)
    audit_timestamp: str = Field(default_factory=utc_now_iso)


class GraphBuildStatus(BaseModel):
    status: str
    schema_version: str = "1.0.0"
    nodes_created: int
    edges_created: int
    suppliers_indexed: int
    components_indexed: int
    rag_links_created: int
    connector_links_created: int
    persisted_path: Optional[str] = None
    built_at: str = Field(default_factory=utc_now_iso)
