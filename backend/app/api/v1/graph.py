from typing import Annotated, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.workspace import get_active_company, get_active_company_for_admin
from backend.app.graph.builder import (
    build_company_knowledge_graph,
    build_knowledge_graph,
    get_company_graph_engine,
)
from backend.app.models.investigation import Company
from backend.app.schemas.graph import (
    EntityResolutionRequest,
    EntityResolutionResult,
    GraphBuildStatus,
    GraphEdgeDetail,
    GraphNodeDetail,
    GraphStatistics,
    GraphTopology,
    SubgraphRequest,
    SubgraphResponse,
    TraversalRequest,
    TraversalResult,
)

router = APIRouter(prefix="/graph", tags=["Knowledge Graph"])


@router.get("/topology", response_model=GraphTopology)
def get_graph_topology(
    limit_nodes: int = Query(default=200, ge=1, le=1000),
    limit_edges: int = Query(default=500, ge=1, le=2000),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Retrieve knowledge graph nodes, edges, and summary statistics scoped to the active company."""
    engine = get_company_graph_engine(db, company)
    return engine.get_topology(limit_nodes=limit_nodes, limit_edges=limit_edges)


@router.get("/statistics", response_model=GraphStatistics)
def get_graph_statistics(
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Retrieve node, edge, provenance, and connectivity statistics scoped to the active company."""
    engine = get_company_graph_engine(db, company)
    return engine.get_statistics()


@router.get("/nodes/{entity_id}", response_model=GraphNodeDetail)
def get_graph_node(
    entity_id: str,
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Retrieve a canonical graph node along with its incoming/outgoing edges and neighbors."""
    engine = get_company_graph_engine(db, company)
    detail = engine.get_node_detail(entity_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Graph node '{entity_id}' not found.")
    return detail


@router.get("/edges/{edge_id}", response_model=GraphEdgeDetail)
def get_graph_edge(
    edge_id: str,
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Retrieve a graph edge with full provenance metadata and endpoint nodes."""
    engine = get_company_graph_engine(db, company)
    detail = engine.get_edge_detail(edge_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Graph edge '{edge_id}' not found.")
    return detail


@router.get("/neighbors/{entity_id}", response_model=SubgraphResponse)
def get_graph_neighbors(
    entity_id: str,
    depth: int = Query(default=1, ge=1, le=4),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Retrieve the local k-hop neighborhood around a graph entity."""
    engine = get_company_graph_engine(db, company)
    if engine.get_node(entity_id) is None:
        raise HTTPException(status_code=404, detail=f"Graph node '{entity_id}' not found.")
    return engine.extract_subgraph(
        SubgraphRequest(center_node_id=entity_id, max_depth=depth, limit=limit)
    )


@router.get("/trace/{entity_id}", response_model=TraversalResult)
def trace_graph_entity(
    entity_id: str,
    direction: Annotated[str, Query()] = "downstream",
    max_depth: Annotated[int, Query(ge=1, le=10)] = 6,
    target_entity_id: Annotated[Optional[str], Query()] = None,
    limit_paths: Annotated[int, Query(ge=1, le=100)] = 25,
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Trace multi-hop upstream, downstream, or bidirectional dependency paths within the active company graph."""
    engine = get_company_graph_engine(db, company)
    try:
        req = TraversalRequest(
            start_entity_id=entity_id,
            target_entity_id=target_entity_id,
            direction=direction,
            max_depth=max_depth,
            limit_paths=limit_paths,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    result = engine.traverse(req)
    if not result.found:
        raise HTTPException(status_code=404, detail=result.message)
    return result


@router.post("/build", response_model=GraphBuildStatus)
def rebuild_knowledge_graph(
    include_rag: bool = Query(default=True),
    include_connectors: bool = Query(default=True),
    persist: bool = Query(default=True),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company_for_admin),
):
    """ADMIN-only: Rebuild and persist the active company's isolated knowledge graph."""
    engine = get_company_graph_engine(db, company)
    if not isinstance(company, Company) or company.is_demo:
        return build_knowledge_graph(
            engine=engine,
            include_rag=include_rag,
            include_connectors=include_connectors,
            persist=persist,
        )
    return build_company_knowledge_graph(
        db=db,
        company=company,
        engine=engine,
        include_rag=include_rag,
        persist=persist,
    )


@router.post("/resolve", response_model=EntityResolutionResult)
def resolve_graph_entity(
    payload: EntityResolutionRequest = Body(...),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Resolve an entity name, alias, or external identifier against the active company graph."""
    engine = get_company_graph_engine(db, company)
    return engine.resolver.resolve(
        query=payload.query,
        expected_type=payload.expected_type,
        external_id=payload.external_id,
        fuzzy_threshold=payload.fuzzy_threshold,
    )


@router.post("/subgraph", response_model=SubgraphResponse)
def extract_graph_subgraph(
    payload: SubgraphRequest = Body(...),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Extract a filtered subgraph by center node, node IDs, node types, or relationship types."""
    engine = get_company_graph_engine(db, company)
    return engine.extract_subgraph(payload)
