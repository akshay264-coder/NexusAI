import pytest
from pydantic import ValidationError

from backend.app.agents.critic_agent import CriticAgent
from backend.app.agents.workflow import investigation_workflow
from backend.app.analytics.propagation import CrossDomainPropagationEngine
from backend.app.analytics.simulation import ScenarioSimulationEngine
from backend.app.api.v1.graph import (
    extract_graph_subgraph,
    get_graph_edge,
    get_graph_neighbors,
    get_graph_node,
    get_graph_statistics,
    get_graph_topology,
    rebuild_knowledge_graph,
    resolve_graph_entity,
    trace_graph_entity,
)
from backend.app.api.v1.scenarios import (
    compare_scenarios,
    get_scenario_history,
    run_scenario,
)
from backend.app.core.database import SessionLocal, init_db
from backend.app.graph.builder import build_knowledge_graph, get_graph_engine
from backend.app.graph.engine import JsonGraphStorageBackend, KnowledgeGraphEngine
from backend.app.graph.resolution import (
    EntityResolutionService,
    normalize_legal_name,
    normalize_text,
)
from backend.app.models.investigation import Investigation
from backend.app.rag.ingestion import DocumentIngestionPipeline
from backend.app.rag.retriever import default_retriever
from backend.app.schemas.analytics import ScenarioComparisonRequest, ScenarioParameters
from backend.app.schemas.graph import (
    EdgeProvenance,
    EntityResolutionRequest,
    GraphEdge,
    GraphNode,
    NodeType,
    ProvenanceType,
    RelationshipType,
    SubgraphRequest,
    TraversalRequest,
)
from fastapi import HTTPException


def _prov(ptype: ProvenanceType = ProvenanceType.SOURCE_SUPPORTED, ev_id: str = "EV-1") -> EdgeProvenance:
    mode_map = {
        ProvenanceType.SOURCE_SUPPORTED: "observed",
        ProvenanceType.CALCULATED: "calculated",
        ProvenanceType.INFERRED: "inferred",
        ProvenanceType.ASSUMED: "assumed",
    }
    return EdgeProvenance(
        provenance_type=ptype,
        evidence_id=ev_id,
        extraction_method="unit_test",
        observation_mode=mode_map[ptype],
    )


# ---------------------------------------------------------------------------
# 1-3. SCHEMAS, CRUD, AND INVALID RELATIONSHIP REJECTION
# ---------------------------------------------------------------------------

def test_graph_schema_validation_and_invalid_relationships():
    with pytest.raises(ValidationError):
        GraphNode(id=" ", canonical_id="N1", node_type=NodeType.SUPPLIER, name="Test")

    with pytest.raises(ValidationError):
        GraphEdge(
            id="E1",
            source_id="N1",
            target_id="N1",  # Self-loop rejected
            relationship_type=RelationshipType.SUPPLIES,
            provenance=_prov(),
            confidence_score=0.9,
        )

    with pytest.raises(ValidationError):
        GraphEdge(
            id="E2",
            source_id="N1",
            target_id="N2",
            relationship_type=RelationshipType.SUPPLIES,
            provenance=_prov(),
            confidence_score=1.5,  # Out of [0, 1] range
        )

    engine = KnowledgeGraphEngine()
    n1 = engine.add_node(GraphNode(id="N1", canonical_id="N1", node_type=NodeType.SUPPLIER, name="Alpha Corp"))
    n2 = engine.add_node(GraphNode(id="N2", canonical_id="N2", node_type=NodeType.COMPONENT, name="Chipset"))
    assert n1.id == "N1" and n2.id == "N2"

    # Missing target node must be rejected
    with pytest.raises(ValueError):
        engine.add_edge(
            GraphEdge(
                id="E-BAD",
                source_id="N1",
                target_id="MISSING-NODE",
                relationship_type=RelationshipType.SUPPLIES,
                provenance=_prov(),
                confidence_score=0.9,
            )
        )

    engine.add_edge(
        GraphEdge(
            id="E-OK",
            source_id="N1",
            target_id="N2",
            relationship_type=RelationshipType.SUPPLIES,
            evidence_ids=["EV-1"],
            provenance=_prov(),
            confidence_score=0.95,
        )
    )
    assert engine.get_edge("E-OK") is not None

    # Removing N1 must cascade-delete E-OK to preserve referential integrity
    assert engine.remove_node("N1") is True
    assert engine.get_edge("E-OK") is None
    assert engine.validate_graph() == []


# ---------------------------------------------------------------------------
# 4-6. ENTITY NORMALIZATION, RESOLUTION, DUPLICATES & COLLISIONS
# ---------------------------------------------------------------------------

def test_entity_normalization_resolution_duplicates_and_collisions():
    assert normalize_text("  Pacific   Silicon  FOUNDRY ") == "pacific silicon foundry"
    assert normalize_legal_name("Shenzhen High-Density PCB Ltd.") == "shenzhen high-density pcb"
    assert normalize_legal_name("Dongguan Lithium Cell Co.") == "dongguan lithium cell"

    svc = EntityResolutionService(default_fuzzy_threshold=0.85)
    svc.register_entity(
        "SUP-001",
        "Pacific Silicon Foundry",
        NodeType.SUPPLIER,
        aliases=["PSF Taiwan", "Pacific Silicon"],
        external_ids={"osh_id": "TW202112345678"},
    )
    svc.register_entity(
        "SUP-003",
        "Shenzhen High-Density PCB Ltd",
        NodeType.SUPPLIER,
        aliases=["SHD PCB"],
    )

    # Exact canonical ID
    r1 = svc.resolve("SUP-001")
    assert r1.resolved is True and r1.canonical_id == "SUP-001" and r1.match_method == "EXACT_CANONICAL_ID"

    # Normalized legal suffix match
    r2 = svc.resolve("  Shenzhen High-Density PCB  Limited ")
    assert r2.resolved is True and r2.canonical_id == "SUP-003"

    # Known alias & external ID
    r3 = svc.resolve("PSF Taiwan")
    assert r3.resolved is True and r3.canonical_id == "SUP-001" and r3.match_method == "KNOWN_ALIAS"

    r4 = svc.resolve("TW202112345678")
    assert r4.resolved is True and r4.canonical_id == "SUP-001" and r4.match_method == "EXACT_EXTERNAL_ID"

    # Uncertain fuzzy match must NOT auto-merge
    r5 = svc.resolve("Pacific Silicon Manufacturing")
    assert r5.resolved is False
    assert r5.resolution_status == "UNCERTAIN_MANUAL_REVIEW"
    assert len(r5.candidates) >= 1

    # Unresolved
    r6 = svc.resolve("Completely Nonexistent Vendor XYZ")
    assert r6.resolved is False and r6.resolution_status == "UNRESOLVED"

    # Duplicate detection & identifier collision
    svc.register_entity(
        "SUP-DUP",
        "Pacific Silicon Foundry Inc.",
        NodeType.SUPPLIER,
        external_ids={"osh_id": "TW202112345678"},
    )
    dups = svc.detect_potential_duplicates()
    assert len(dups) >= 1
    assert {dups[0]["entity_a"], dups[0]["entity_b"]} == {"SUP-001", "SUP-DUP"}

    collision = svc.resolve("Pacific Silicon", external_id="TW202112345678")
    assert collision.resolved is False
    assert collision.match_method == "EXTERNAL_ID_COLLISION"


# ---------------------------------------------------------------------------
# 7-11. DYNAMIC BUILD, RAG/CONNECTOR PROVENANCE, PERSISTENCE & RELOAD
# ---------------------------------------------------------------------------

def test_dynamic_graph_build_provenance_and_persistence(tmp_path):
    persist_file = tmp_path / "kg_test.json"
    storage = JsonGraphStorageBackend(file_path=persist_file)
    engine = KnowledgeGraphEngine(storage=storage)

    # Ensure RAG has at least one chunk mentioning Pacific Silicon Foundry
    pipeline = DocumentIngestionPipeline()
    _, chunks = pipeline.process_file(
        "supplier_audit.txt",
        b"Pacific Silicon Foundry supplies 5nm Edge AI Microcontroller units from Taiwan.",
        entity_association="Apex Global Technologies",
    )
    default_retriever.insert_chunks(chunks)

    status = build_knowledge_graph(
        engine=engine,
        include_rag=True,
        include_connectors=True,
        persist=True,
    )
    assert status.status == "BUILT"
    assert status.suppliers_indexed >= 6
    assert status.components_indexed >= 5
    assert status.rag_links_created >= 1
    assert status.connector_links_created >= 1
    assert persist_file.exists()

    # All 6 synthetic suppliers must be present (not just SUP-001 and SUP-005)
    for sid in ["SUP-001", "SUP-002", "SUP-003", "SUP-004", "SUP-005", "SUP-006"]:
        assert engine.get_node(sid) is not None

    # Verify RAG & Connector provenance edges
    rag_edges = [
        e for e in engine.list_edges(RelationshipType.SUPPORTS)
        if e.provenance.rag_chunk_id is not None
    ]
    assert len(rag_edges) >= 1
    assert rag_edges[0].provenance.provenance_type == ProvenanceType.SOURCE_SUPPORTED

    conn_edges = [
        e for e in engine.list_edges()
        if e.provenance.connector_source in {"Open Supply Hub", "SEC EDGAR"}
    ]
    assert len(conn_edges) >= 1

    # Reload from JSON persistence into a fresh engine
    reloaded = KnowledgeGraphEngine(storage=JsonGraphStorageBackend(file_path=persist_file))
    topo = reloaded.load()
    assert topo is not None
    assert reloaded.get_statistics().total_nodes == engine.get_statistics().total_nodes
    assert reloaded.get_statistics().total_edges == engine.get_statistics().total_edges
    assert reloaded.validate_graph() == []


# ---------------------------------------------------------------------------
# 12-15. MULTI-HOP TRAVERSAL, PROPAGATION & UNKNOWN SUPPLIER HANDLING
# ---------------------------------------------------------------------------

def test_multi_hop_traversal_cycles_and_propagation(tmp_path):
    engine = KnowledgeGraphEngine(storage=JsonGraphStorageBackend(file_path=tmp_path / "t.json"))
    # Custom topology: 2 suppliers feeding 1 shared component + cycle
    for nid, ntype, name in [
        ("S1", NodeType.SUPPLIER, "Supplier One"),
        ("S2", NodeType.SUPPLIER, "Supplier Two"),
        ("C1", NodeType.COMPONENT, "Shared PCB"),
        ("P1", NodeType.PRODUCT, "Flagship Device"),
    ]:
        engine.add_node(GraphNode(id=nid, canonical_id=nid, node_type=ntype, name=name))

    engine.add_edge(GraphEdge(id="E1", source_id="S1", target_id="C1", relationship_type=RelationshipType.SUPPLIES, provenance=_prov(), confidence_score=0.9))
    engine.add_edge(GraphEdge(id="E2", source_id="S2", target_id="C1", relationship_type=RelationshipType.SUPPLIES, provenance=_prov(), confidence_score=0.9))
    engine.add_edge(GraphEdge(id="E3", source_id="C1", target_id="P1", relationship_type=RelationshipType.PRODUCES, provenance=_prov(), confidence_score=0.9))
    engine.add_edge(GraphEdge(id="E-CYC", source_id="P1", target_id="C1", relationship_type=RelationshipType.USES_COMPONENT, provenance=_prov(), confidence_score=0.9))

    # Upstream from P1 must find both S1 and S2 without infinite loop despite P1->C1 cycle
    up = engine.traverse(TraversalRequest(start_entity_id="P1", direction="upstream", max_depth=5))
    assert up.found is True
    reachable_ids = {n.id for n in up.reachable_nodes}
    assert {"C1", "S1", "S2"}.issubset(reachable_ids)

    # Cross-domain propagation on shared graph for SUP-003 (SmartHub) and unknown supplier
    shared = get_graph_engine()
    prop = CrossDomainPropagationEngine(graph_engine=shared)
    res_sup3 = prop.trace_disruption(supplier_id="SUP-003", disruption_days=40)
    assert res_sup3.found is True
    assert res_sup3.origin_supplier_id == "SUP-003"
    assert "Apex SmartHub Home" in res_sup3.impacted_products

    # Unknown supplier must NOT silently fall back to SUP-001
    res_unknown = prop.trace_disruption(supplier_id="SUP-999", disruption_days=45)
    assert res_unknown.found is False
    assert res_unknown.propagation_chain == []
    assert res_unknown.total_financial_exposure_usd == 0.0


# ---------------------------------------------------------------------------
# 16-17. SCENARIO DEMAND FLUCTUATION & COMPARISON
# ---------------------------------------------------------------------------

def test_scenario_demand_fluctuation_and_comparison():
    base_params = ScenarioParameters(
        scenario_name="Baseline 45d Halt",
        affected_supplier_id="SUP-001",
        disruption_duration_days=45,
        demand_fluctuation_pct=0.0,
    )
    surge_params = ScenarioParameters(
        scenario_name="Demand Surge +50% + Halt",
        affected_supplier_id="SUP-001",
        disruption_duration_days=45,
        demand_fluctuation_pct=50.0,
    )
    mitigated_params = ScenarioParameters(
        scenario_name="Mitigated Dual-Source",
        affected_supplier_id="SUP-001",
        disruption_duration_days=45,
        alternative_supplier_available=True,
        alternative_supplier_lead_time_delay_days=5,
        alternative_supplier_cost_premium_pct=20.0,
    )

    base_res = ScenarioSimulationEngine.simulate(base_params)
    surge_res = ScenarioSimulationEngine.simulate(surge_params)
    # +50% demand burns inventory faster (30d -> 20d buffer), increasing downtime and revenue loss
    assert surge_res.available_buffer_days < base_res.available_buffer_days
    assert surge_res.net_downtime_days > base_res.net_downtime_days
    assert surge_res.stressed.revenue_loss_usd > base_res.stressed.revenue_loss_usd

    comp = ScenarioSimulationEngine.compare_scenarios([base_params, surge_params, mitigated_params])
    assert comp.total_scenarios == 3
    assert comp.most_severe_scenario == "Demand Surge +50% + Halt"
    assert comp.most_resilient_scenario == "Mitigated Dual-Source"


# ---------------------------------------------------------------------------
# 18-19. GRAPH & SCENARIO API ENDPOINTS
# ---------------------------------------------------------------------------

def test_graph_and_scenario_api_endpoints():
    build_status = rebuild_knowledge_graph(include_rag=True, include_connectors=True, persist=False)
    assert build_status.nodes_created >= 15

    topo = get_graph_topology(limit_nodes=100, limit_edges=200)
    assert topo.statistics.total_nodes >= 15

    stats = get_graph_statistics()
    assert stats.total_edges >= 15

    node_detail = get_graph_node("SUP-001")
    assert node_detail.node.id == "SUP-001"
    assert len(node_detail.outgoing_edges) >= 1

    edge_id = node_detail.outgoing_edges[0].id
    edge_detail = get_graph_edge(edge_id)
    assert edge_detail.edge.id == edge_id

    neighbors = get_graph_neighbors("SUP-001", depth=2, limit=50)
    assert len(neighbors.nodes) >= 2

    trace = trace_graph_entity("SUP-001", direction="downstream", max_depth=6)
    assert trace.found is True and trace.total_paths >= 1

    with pytest.raises(HTTPException) as exc_info:
        trace_graph_entity("SUP-NONEXISTENT")
    assert exc_info.value.status_code == 404

    resolved = resolve_graph_entity(EntityResolutionRequest(query="Pacific Silicon Foundry"))
    assert resolved.resolved is True and resolved.canonical_id == "SUP-001"

    subgraph = extract_graph_subgraph(SubgraphRequest(center_node_id="SUP-001", max_depth=2))
    assert len(subgraph.nodes) >= 2

    # Scenario APIs with DB persistence
    init_db()
    with SessionLocal() as db:
        inv = Investigation(
            title="Phase 5 Scenario API Test",
            description="Test persistence",
            target_entity="Apex Global Technologies",
        )
        db.add(inv)
        db.commit()
        db.refresh(inv)

        sim_res = run_scenario(
            params=ScenarioParameters(scenario_name="API Test Scenario", demand_fluctuation_pct=25.0),
            investigation_id=inv.id,
            db=db,
        )
        assert sim_res.available_buffer_days < 30.0

        history = get_scenario_history(inv.id, db=db)
        assert len(history) == 1
        assert history[0]["parameters"]["demand_fluctuation_pct"] == 25.0

    comp_res = compare_scenarios(
        ScenarioComparisonRequest(
            scenarios=[
                ScenarioParameters(scenario_name="S1", disruption_duration_days=45),
                ScenarioParameters(scenario_name="S2", disruption_duration_days=45, alternative_supplier_available=True, alternative_supplier_lead_time_delay_days=5),
            ]
        )
    )
    assert comp_res.total_scenarios == 2


# ---------------------------------------------------------------------------
# 20-21. LANGGRAPH GRAPH CONTEXT & CRITIC UNSUPPORTED CLAIM REJECTION
# ---------------------------------------------------------------------------

def test_langgraph_graph_context_and_critic_rejection():
    state = {
        "investigation_id": "TEST-P5-WF",
        "user_query": "Simulate 45-day disruption risk for Pacific Silicon Foundry",
        "target_company": "Apex Global Technologies",
        "input_datasets": {},
        "scenario_parameters": {
            "scenario_name": "Taiwan Halt",
            "affected_supplier_id": "SUP-001",
            "disruption_duration_days": 45,
        },
        "financial_findings": None,
        "supplier_findings": None,
        "operational_findings": None,
        "scenario_findings": None,
        "propagation_findings": None,
        "graph_context": None,
        "evidence_references": [],
        "contradictions": [],
        "critic_approved": False,
        "critic_feedback": None,
        "verification_results": None,
        "final_report": None,
        "investigation_status": "CREATED",
        "active_subtasks": [],
        "completed_subtasks": [],
        "current_phase": "INIT",
        "next_agent": None,
        "retry_count": 0,
        "max_retries": 2,
        "agent_execution_history": [],
        "created_at": "2026-12-04T10:00:00Z",
        "updated_at": "2026-12-04T10:00:00Z",
    }

    result = investigation_workflow.run(state)
    assert result["investigation_status"] == "COMPLETED"
    assert result["graph_context"] is not None
    assert len(result["graph_context"]["supplier_dependencies"]) >= 1
    assert len(result["graph_context"]["financial_exposure_paths"]) >= 1
    assert "knowledge_graph_summary" in result["final_report"]
    assert "epistemic_breakdown" in result["final_report"]

    # Critic must reject unsupported INFERRED graph claims with no evidence_ids
    critic = CriticAgent()
    bad_state = dict(result)
    bad_state["critic_approved"] = False
    bad_state["verification_results"] = None
    bad_state["graph_context"] = {
        "graph_claims": [
            {
                "claim": "Supplier X secretly shares a port with Supplier Y",
                "provenance_type": "INFERRED",
                "evidence_ids": [],
            }
        ]
    }
    audited = critic.execute(bad_state)
    assert audited["critic_approved"] is False
    assert audited["verification_results"]["status"] == "REJECTED"
    assert any(c["field"] == "graph_evidence_grounding" for c in audited["contradictions"])
