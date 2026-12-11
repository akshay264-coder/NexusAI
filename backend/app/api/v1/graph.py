from typing import Annotated, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query

from backend.app.graph.builder import build_knowledge_graph, get_graph_engine
from backend.app.models.investigation import User
from backend.app.security.auth import UserRole, require_roles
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
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve knowledge graph nodes, edges, and summary statistics."""
    engine = get_graph_engine()
    return engine.get_topology(limit_nodes=limit_nodes, limit_edges=limit_edges)


@router.get("/statistics", response_model=GraphStatistics)
def get_graph_statistics(
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve node, edge, provenance, and connectivity statistics."""
    engine = get_graph_engine()
    return engine.get_statistics()


@router.get("/nodes/{entity_id}", response_model=GraphNodeDetail)
def get_graph_node(
    entity_id: str,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve a canonical graph node along with its incoming/outgoing edges and neighbors."""
    engine = get_graph_engine()
    detail = engine.get_node_detail(entity_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Graph node '{entity_id}' not found.")
    return detail


@router.get("/edges/{edge_id}", response_model=GraphEdgeDetail)
def get_graph_edge(
    edge_id: str,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve a graph edge with full provenance metadata and endpoint nodes."""
    engine = get_graph_engine()
    detail = engine.get_edge_detail(edge_id)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Graph edge '{edge_id}' not found.")
    return detail


@router.get("/neighbors/{entity_id}", response_model=SubgraphResponse)
def get_graph_neighbors(
    entity_id: str,
    depth: int = Query(default=1, ge=1, le=4),
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve the local k-hop neighborhood around a graph entity."""
    engine = get_graph_engine()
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
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Trace multi-hop upstream, downstream, or bidirectional dependency paths from an entity."""
    engine = get_graph_engine()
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
    _: User = Depends(require_roles(UserRole.ADMIN)),
):
    """ADMIN-only: Dynamically rebuild and persist the knowledge graph from datasets, RAG, and connectors."""
    engine = get_graph_engine()
    return build_knowledge_graph(
        engine=engine,
        include_rag=include_rag,
        include_connectors=include_connectors,
        persist=persist,
    )


@router.post("/resolve", response_model=EntityResolutionResult)
def resolve_graph_entity(
    payload: EntityResolutionRequest = Body(...),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Resolve an entity name, alias, or external identifier against canonical graph entities."""
    engine = get_graph_engine()
    return engine.resolver.resolve(
        query=payload.query,
        expected_type=payload.expected_type,
        external_id=payload.external_id,
        fuzzy_threshold=payload.fuzzy_threshold,
    )


@router.post("/subgraph", response_model=SubgraphResponse)
def extract_graph_subgraph(
    payload: SubgraphRequest = Body(...),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Extract a filtered subgraph by center node, node IDs, node types, or relationship types."""
    engine = get_graph_engine()
    return engine.extract_subgraph(payload)
