import json
from collections import Counter, deque
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple
import networkx as nx

from backend.app.graph.resolution import EntityResolutionService
from backend.app.schemas.graph import (
    EdgeProvenance,
    GraphEdge,
    GraphEdgeDetail,
    GraphNode,
    GraphNodeDetail,
    GraphStatistics,
    GraphTopology,
    NodeType,
    ProvenanceType,
    RelationshipType,
    SubgraphRequest,
    SubgraphResponse,
    TraversalPath,
    TraversalRequest,
    TraversalResult,
    utc_now_iso,
)

DEFAULT_GRAPH_PERSIST_PATH = Path("data/knowledge_graph.json")


class GraphStorageBackend:
    """Abstract storage interface for persisting and loading knowledge graph topologies."""

    def save(self, topology: GraphTopology) -> str:
        raise NotImplementedError

    def load(self) -> Optional[GraphTopology]:
        raise NotImplementedError


class JsonGraphStorageBackend(GraphStorageBackend):
    """Versioned JSON file persistence backend for local zero-infrastructure operation."""

    def __init__(self, file_path: Path = DEFAULT_GRAPH_PERSIST_PATH):
        self.file_path = Path(file_path)

    def save(self, topology: GraphTopology) -> str:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        payload = topology.model_copy(update={"persisted_at": utc_now_iso()})
        self.file_path.write_text(payload.model_dump_json(indent=2), encoding="utf-8")
        return str(self.file_path)

    def load(self) -> Optional[GraphTopology]:
        if not self.file_path.exists():
            return None
        raw = self.file_path.read_text(encoding="utf-8")
        data = json.loads(raw)
        return GraphTopology.model_validate(data)


class KnowledgeGraphEngine:
    """Managed NetworkX-backed directed knowledge graph engine with entity resolution and provenance."""

    def __init__(self, storage: Optional[GraphStorageBackend] = None):
        self.graph: nx.DiGraph = nx.DiGraph()
        self._nodes: Dict[str, GraphNode] = {}
        self._edges: Dict[str, GraphEdge] = {}
        self.resolver = EntityResolutionService()
        self.storage: GraphStorageBackend = storage or JsonGraphStorageBackend()
        self.last_build_status: Optional[Dict[str, Any]] = None

    def clear(self) -> None:
        self.graph.clear()
        self._nodes.clear()
        self._edges.clear()
        self.resolver = EntityResolutionService()

    # ------------------------------------------------------------------
    # Node & Edge CRUD with Referential Integrity
    # ------------------------------------------------------------------

    def add_node(self, node: GraphNode) -> GraphNode:
        self._nodes[node.id] = node
        self.graph.add_node(
            node.id,
            canonical_id=node.canonical_id,
            node_type=node.node_type.value,
            name=node.name,
            aliases=list(node.aliases),
            attributes=dict(node.attributes),
        )
        ext_ids = {}
        for idx, sid in enumerate(node.source_ids):
            ext_ids[f"src_{idx}"] = sid
        self.resolver.register_entity(
            canonical_id=node.canonical_id,
            name=node.name,
            node_type=node.node_type,
            aliases=node.aliases,
            external_ids=ext_ids,
        )
        return node

    def update_node(
        self,
        node_id: str,
        attributes: Optional[Dict[str, Any]] = None,
        aliases: Optional[List[str]] = None,
        source_ids: Optional[List[str]] = None,
    ) -> GraphNode:
        if node_id not in self._nodes:
            raise KeyError(f"Node '{node_id}' does not exist.")
        existing = self._nodes[node_id]
        merged_attrs = {**existing.attributes, **(attributes or {})}
        merged_aliases = list(dict.fromkeys(existing.aliases + (aliases or [])))
        merged_sources = list(dict.fromkeys(existing.source_ids + (source_ids or [])))
        updated = existing.model_copy(
            update={
                "attributes": merged_attrs,
                "aliases": merged_aliases,
                "source_ids": merged_sources,
                "updated_at": utc_now_iso(),
            }
        )
        return self.add_node(updated)

    def remove_node(self, node_id: str) -> bool:
        if node_id not in self._nodes:
            return False
        # Maintain referential integrity by removing incident edges first
        incident_ids = [
            eid
            for eid, edge in self._edges.items()
            if edge.source_id == node_id or edge.target_id == node_id
        ]
        for eid in incident_ids:
            self.remove_edge(eid)
        del self._nodes[node_id]
        if node_id in self.graph:
            self.graph.remove_node(node_id)
        return True

    def add_edge(self, edge: GraphEdge) -> GraphEdge:
        if edge.source_id not in self._nodes:
            raise ValueError(f"Invalid edge source_id '{edge.source_id}': node does not exist.")
        if edge.target_id not in self._nodes:
            raise ValueError(f"Invalid edge target_id '{edge.target_id}': node does not exist.")
        self._edges[edge.id] = edge
        self.graph.add_edge(
            edge.source_id,
            edge.target_id,
            id=edge.id,
            relationship_type=edge.relationship_type.value,
            confidence_score=edge.confidence_score,
            provenance_type=edge.provenance.provenance_type.value,
            evidence_ids=list(edge.evidence_ids),
            attributes=dict(edge.attributes),
        )
        return edge

    def remove_edge(self, edge_id: str) -> bool:
        edge = self._edges.pop(edge_id, None)
        if edge is None:
            return False
        if self.graph.has_edge(edge.source_id, edge.target_id):
            # Only remove nx edge if no other edge connects same pair
            remaining = [
                e for e in self._edges.values()
                if e.source_id == edge.source_id and e.target_id == edge.target_id
            ]
            if not remaining:
                self.graph.remove_edge(edge.source_id, edge.target_id)
            else:
                latest = remaining[-1]
                self.graph.add_edge(
                    latest.source_id,
                    latest.target_id,
                    id=latest.id,
                    relationship_type=latest.relationship_type.value,
                    confidence_score=latest.confidence_score,
                    provenance_type=latest.provenance.provenance_type.value,
                    evidence_ids=list(latest.evidence_ids),
                    attributes=dict(latest.attributes),
                )
        return True

    # ------------------------------------------------------------------
    # Lookup, Filtering, Validation & Statistics
    # ------------------------------------------------------------------

    def get_node(self, node_id: str) -> Optional[GraphNode]:
        if node_id in self._nodes:
            return self._nodes[node_id]
        # Try resolution by alias or canonical_id
        res = self.resolver.resolve(node_id)
        if res.resolved and res.canonical_id and res.canonical_id in self._nodes:
            return self._nodes[res.canonical_id]
        return None

    def get_edge(self, edge_id: str) -> Optional[GraphEdge]:
        return self._edges.get(edge_id)

    def get_node_detail(self, node_id: str) -> Optional[GraphNodeDetail]:
        node = self.get_node(node_id)
        if not node:
            return None
        incoming = [e for e in self._edges.values() if e.target_id == node.id]
        outgoing = [e for e in self._edges.values() if e.source_id == node.id]
        neighbor_ids = {e.source_id for e in incoming} | {e.target_id for e in outgoing}
        neighbors = [self._nodes[nid] for nid in sorted(neighbor_ids) if nid in self._nodes]
        return GraphNodeDetail(
            node=node,
            incoming_edges=incoming,
            outgoing_edges=outgoing,
            neighbors=neighbors,
        )

    def get_edge_detail(self, edge_id: str) -> Optional[GraphEdgeDetail]:
        edge = self.get_edge(edge_id)
        if not edge:
            return None
        src = self._nodes.get(edge.source_id)
        tgt = self._nodes.get(edge.target_id)
        if not src or not tgt:
            return None
        return GraphEdgeDetail(edge=edge, source_node=src, target_node=tgt)

    def list_nodes(self, node_type: Optional[NodeType] = None) -> List[GraphNode]:
        nodes = list(self._nodes.values())
        if node_type is not None:
            nodes = [n for n in nodes if n.node_type == node_type]
        return nodes

    def list_edges(self, relationship_type: Optional[RelationshipType] = None) -> List[GraphEdge]:
        edges = list(self._edges.values())
        if relationship_type is not None:
            edges = [e for e in edges if e.relationship_type == relationship_type]
        return edges

    def validate_graph(self) -> List[str]:
        errors: List[str] = []
        for eid, edge in self._edges.items():
            if edge.source_id not in self._nodes:
                errors.append(f"Edge '{eid}' references missing source_id '{edge.source_id}'.")
            if edge.target_id not in self._nodes:
                errors.append(f"Edge '{eid}' references missing target_id '{edge.target_id}'.")
            if edge.source_id == edge.target_id:
                errors.append(f"Edge '{eid}' is a self-loop on '{edge.source_id}'.")
        return errors

    def get_statistics(self) -> GraphStatistics:
        node_counts = Counter(n.node_type.value for n in self._nodes.values())
        edge_counts = Counter(e.relationship_type.value for e in self._edges.values())
        prov_counts = Counter(e.provenance.provenance_type.value for e in self._edges.values())
        n_nodes = len(self._nodes)
        n_edges = len(self._edges)
        components = nx.number_weakly_connected_components(self.graph) if n_nodes > 0 else 0
        density = round(nx.density(self.graph), 4) if n_nodes > 1 else 0.0
        return GraphStatistics(
            total_nodes=n_nodes,
            total_edges=n_edges,
            node_counts_by_type=dict(node_counts),
            edge_counts_by_type=dict(edge_counts),
            provenance_counts=dict(prov_counts),
            connected_components=components,
            density=density,
        )

    def get_topology(self, limit_nodes: int = 500, limit_edges: int = 1000) -> GraphTopology:
        nodes = list(self._nodes.values())[:limit_nodes]
        node_ids = {n.id for n in nodes}
        edges = [
            e for e in self._edges.values()
            if e.source_id in node_ids and e.target_id in node_ids
        ][:limit_edges]
        return GraphTopology(
            nodes=nodes,
            edges=edges,
            statistics=self.get_statistics(),
        )

    # ------------------------------------------------------------------
    # Subgraph & General Multi-Hop Traversal
    # ------------------------------------------------------------------

    def extract_subgraph(self, request: SubgraphRequest) -> SubgraphResponse:
        selected_ids: Set[str] = set()
        if request.center_node_id:
            center = self.get_node(request.center_node_id)
            if center:
                queue = deque([(center.id, 0)])
                visited = {center.id}
                while queue:
                    curr, depth = queue.popleft()
                    selected_ids.add(curr)
                    if depth >= request.max_depth:
                        continue
                    neighbors = list(self.graph.successors(curr)) + list(self.graph.predecessors(curr))
                    for nb in neighbors:
                        if nb not in visited:
                            visited.add(nb)
                            queue.append((nb, depth + 1))
        elif request.node_ids:
            for nid in request.node_ids:
                node = self.get_node(nid)
                if node:
                    selected_ids.add(node.id)
        else:
            selected_ids = set(self._nodes.keys())

        if request.node_types:
            allowed_types = set(request.node_types)
            selected_ids = {nid for nid in selected_ids if self._nodes[nid].node_type in allowed_types}

        truncated = len(selected_ids) > request.limit
        ordered_ids = sorted(selected_ids)[:request.limit]
        final_id_set = set(ordered_ids)
        nodes = [self._nodes[nid] for nid in ordered_ids]

        edges = [
            e for e in self._edges.values()
            if e.source_id in final_id_set
            and e.target_id in final_id_set
            and (request.relationship_types is None or e.relationship_type in request.relationship_types)
        ]
        return SubgraphResponse(nodes=nodes, edges=edges, truncated=truncated)

    def _edges_between(
        self,
        u: str,
        v: str,
        rel_filter: Optional[Set[RelationshipType]] = None,
    ) -> Optional[GraphEdge]:
        for edge in self._edges.values():
            if edge.source_id == u and edge.target_id == v:
                if rel_filter is None or edge.relationship_type in rel_filter:
                    return edge
        return None

    def traverse(self, request: TraversalRequest) -> TraversalResult:
        """Perform cycle-safe, multi-hop BFS/DFS traversal in downstream, upstream, or bidirectional mode."""
        start_node = self.get_node(request.start_entity_id)
        if not start_node:
            return TraversalResult(
                start_entity_id=request.start_entity_id,
                resolved_canonical_id=None,
                found=False,
                direction=request.direction,
                max_depth=request.max_depth,
                total_paths=0,
                paths=[],
                reachable_nodes=[],
                message=f"Entity '{request.start_entity_id}' not found in knowledge graph.",
            )

        rel_filter = set(request.relationship_types) if request.relationship_types else None

        # Build filtered traversal view
        view = nx.DiGraph()
        for nid in self._nodes:
            view.add_node(nid)
        for edge in self._edges.values():
            if rel_filter is not None and edge.relationship_type not in rel_filter:
                continue
            if request.direction in {"downstream", "both"}:
                view.add_edge(edge.source_id, edge.target_id, edge_id=edge.id)
            if request.direction in {"upstream", "both"}:
                view.add_edge(edge.target_id, edge.source_id, edge_id=edge.id)

        # BFS to find reachable nodes within max_depth
        visited_depth: Dict[str, int] = {start_node.id: 0}
        queue = deque([(start_node.id, 0)])
        while queue:
            curr, d = queue.popleft()
            if d >= request.max_depth:
                continue
            for nxt in view.successors(curr):
                if nxt not in visited_depth:
                    visited_depth[nxt] = d + 1
                    queue.append((nxt, d + 1))

        reachable_ids = [nid for nid in visited_depth if nid != start_node.id]
        reachable_nodes = [self._nodes[nid] for nid in reachable_ids if nid in self._nodes]

        # Determine target endpoints
        if request.target_entity_id:
            target_node = self.get_node(request.target_entity_id)
            if not target_node or target_node.id not in visited_depth:
                return TraversalResult(
                    start_entity_id=request.start_entity_id,
                    resolved_canonical_id=start_node.canonical_id,
                    found=True,
                    direction=request.direction,
                    max_depth=request.max_depth,
                    total_paths=0,
                    paths=[],
                    reachable_nodes=reachable_nodes,
                    message=f"No path found from '{start_node.id}' to '{request.target_entity_id}' within depth {request.max_depth}.",
                )
            targets = [target_node.id]
        else:
            # Terminal nodes (out_degree == 0 in traversal view) or deepest reachable nodes
            terminals = [nid for nid in reachable_ids if view.out_degree(nid) == 0]
            targets = terminals if terminals else reachable_ids

        # Collect unique simple paths (cycle-safe)
        seen_signatures: Set[Tuple[str, ...]] = set()
        traversal_paths: List[TraversalPath] = []
        for tgt in targets:
            if len(traversal_paths) >= request.limit_paths:
                break
            try:
                for raw_path in nx.all_simple_paths(view, source=start_node.id, target=tgt, cutoff=request.max_depth):
                    sig = tuple(raw_path)
                    if sig in seen_signatures:
                        continue
                    seen_signatures.add(sig)

                    ordered_nodes = [self._nodes[nid] for nid in raw_path]
                    ordered_edges: List[GraphEdge] = []
                    prov_statuses: List[ProvenanceType] = []
                    ev_ids: List[str] = []
                    confidences: List[float] = []

                    for i in range(len(raw_path) - 1):
                        u, v = raw_path[i], raw_path[i + 1]
                        edge_id = view[u][v]["edge_id"]
                        edge_obj = self._edges[edge_id]
                        ordered_edges.append(edge_obj)
                        prov_statuses.append(edge_obj.provenance.provenance_type)
                        ev_ids.extend(edge_obj.evidence_ids)
                        confidences.append(edge_obj.confidence_score)

                    traversal_paths.append(
                        TraversalPath(
                            ordered_nodes=ordered_nodes,
                            ordered_edges=ordered_edges,
                            hop_count=len(ordered_edges),
                            provenance_statuses=prov_statuses,
                            evidence_ids=list(dict.fromkeys(ev_ids)),
                            min_confidence=min(confidences) if confidences else 1.0,
                            attributes={"start": start_node.id, "end": tgt},
                        )
                    )
                    if len(traversal_paths) >= request.limit_paths:
                        break
            except nx.NetworkXNoPath:
                continue

        return TraversalResult(
            start_entity_id=request.start_entity_id,
            resolved_canonical_id=start_node.canonical_id,
            found=True,
            direction=request.direction,
            max_depth=request.max_depth,
            total_paths=len(traversal_paths),
            paths=traversal_paths,
            reachable_nodes=reachable_nodes,
            message=f"Found {len(traversal_paths)} path(s) from '{start_node.name}' ({start_node.id}).",
        )

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self) -> str:
        errors = self.validate_graph()
        if errors:
            raise ValueError(f"Cannot persist invalid graph: {errors[0]}")
        topology = GraphTopology(
            nodes=list(self._nodes.values()),
            edges=list(self._edges.values()),
            statistics=self.get_statistics(),
        )
        return self.storage.save(topology)

    def load(self) -> Optional[GraphTopology]:
        topology = self.storage.load()
        if topology is None:
            return None
        self.clear()
        for node in topology.nodes:
            self.add_node(node)
        for edge in topology.edges:
            self.add_edge(edge)
        errors = self.validate_graph()
        if errors:
            raise ValueError(f"Loaded graph failed validation: {errors[0]}")
        return topology
