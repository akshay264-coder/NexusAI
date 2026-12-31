import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.app.analytics.financial import FinancialIntelligenceEngine
from backend.app.analytics.operational import OperationalIntelligenceEngine
from backend.app.analytics.supplier import SupplierRiskEngine
from backend.app.connectors.sources import CONNECTOR_REGISTRY
from backend.app.graph.engine import JsonGraphStorageBackend, KnowledgeGraphEngine
from backend.app.rag.retriever import default_retriever
from backend.app.schemas.analytics import (
    FinancialStatementInput,
    InventoryRecord,
    SupplierRecord,
)
from backend.app.schemas.graph import (
    EdgeProvenance,
    GraphBuildStatus,
    GraphEdge,
    GraphNode,
    NodeType,
    ProvenanceType,
    RelationshipType,
)

SYNTHETIC_DIR = Path("datasets/synthetic")


def _slug(val: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "-", val.upper()).strip("-")


def build_knowledge_graph(
    engine: Optional[KnowledgeGraphEngine] = None,
    suppliers: Optional[List[SupplierRecord]] = None,
    inventory: Optional[List[InventoryRecord]] = None,
    financials: Optional[FinancialStatementInput] = None,
    include_rag: bool = True,
    include_connectors: bool = True,
    persist: bool = True,
) -> GraphBuildStatus:
    """Dynamically construct the enterprise knowledge graph from datasets, RAG chunks, and connectors."""
    kg = engine or default_graph_engine
    kg.clear()

    from backend.app.api.v1.analytics import (
        _load_default_financials,
        _load_default_inventory,
        _load_default_suppliers,
    )

    supp_list = suppliers if suppliers is not None else _load_default_suppliers()
    inv_list = inventory if inventory is not None else _load_default_inventory()
    fin_input = financials if financials is not None else _load_default_financials()

    # Deterministic analytics calculations for derived node attributes
    supp_report = SupplierRiskEngine.analyze(supp_list) if supp_list else None
    ops_report = OperationalIntelligenceEngine.analyze(inv_list) if inv_list else None
    fin_report = FinancialIntelligenceEngine.analyze(fin_input) if fin_input else None

    # 1. Core Company Node
    company_id = "COMP-APEX"
    kg.add_node(
        GraphNode(
            id=company_id,
            canonical_id=company_id,
            node_type=NodeType.COMPANY,
            name=fin_input.entity_name or "Apex Global Technologies",
            aliases=["Apex Global", "Apex Technologies", "APEX"],
            attributes={
                "period": fin_input.period,
                "revenue_usd": fin_input.revenue,
                "composite_risk_score": fin_report.composite_financial_risk_score if fin_report else None,
                "risk_level": fin_report.risk_level if fin_report else None,
            },
            source_ids=["0001018724"],
        )
    )

    # 2. Financial Metric Nodes (Calculated & Source-Supported)
    fin_nodes = [
        (
            "FIN-REVENUE",
            "Corporate Revenue",
            {"value_usd": fin_input.revenue, "period": fin_input.period},
        ),
        (
            "FIN-WORKING-CAPITAL",
            "Working Capital",
            {
                "value_usd": fin_report.liquidity.working_capital.value if fin_report else None,
                "current_ratio": fin_report.liquidity.current_ratio.value if fin_report else None,
            },
        ),
        (
            "FIN-CASH-FLOW",
            "Operating Cash & Liquidity Reserves",
            {
                "cash_balance_usd": fin_input.cash_and_equivalents,
                "operating_cash_flow_usd": fin_input.operating_cash_flow,
            },
        ),
        (
            "FIN-DEBT-COVENANT",
            "Syndicated Debt Covenant (Quick Ratio >= 1.0)",
            {
                "quick_ratio": fin_report.liquidity.quick_ratio.value if fin_report else None,
                "altman_z_score": fin_report.altman_z_score.z_score if fin_report else None,
                "threshold_quick_ratio": 1.0,
            },
        ),
    ]
    for fid, fname, fattrs in fin_nodes:
        kg.add_node(
            GraphNode(
                id=fid,
                canonical_id=fid,
                node_type=NodeType.FINANCIAL_METRIC,
                name=fname,
                attributes=fattrs,
                source_ids=[f"FIN-{fin_input.period}"],
            )
        )

    fin_chain = [
        ("EDGE-COMP-REV", company_id, "FIN-REVENUE", RelationshipType.DEPENDS_ON, "Revenue supports enterprise operations"),
        ("EDGE-REV-WC", "FIN-REVENUE", "FIN-WORKING-CAPITAL", RelationshipType.AFFECTS, "Revenue inflows replenish working capital"),
        ("EDGE-WC-CASH", "FIN-WORKING-CAPITAL", "FIN-CASH-FLOW", RelationshipType.AFFECTS, "Working capital efficiency drives operating cash"),
        ("EDGE-CASH-COV", "FIN-CASH-FLOW", "FIN-DEBT-COVENANT", RelationshipType.AFFECTS, "Liquidity reserves govern debt covenant compliance"),
    ]
    for eid, src, tgt, rel, desc in fin_chain:
        kg.add_edge(
            GraphEdge(
                id=eid,
                source_id=src,
                target_id=tgt,
                relationship_type=rel,
                attributes={"description": desc},
                evidence_ids=[f"FIN-{fin_input.period}"],
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.CALCULATED,
                    dataset_name="financial_statements.csv",
                    record_id=fin_input.period,
                    supporting_text=desc,
                    extraction_method="FinancialIntelligenceEngine",
                    observation_mode="calculated",
                ),
                confidence_score=0.96,
            )
        )

    # 3. Suppliers & Countries (All suppliers dynamically ingested)
    supp_score_map = (
        {s.supplier_id: s for s in supp_report.supplier_rankings}
        if supp_report
        else {}
    )
    countries_added = set()
    for sup in supp_list:
        country_id = f"COUNTRY-{_slug(sup.country)}"
        if country_id not in countries_added:
            kg.add_node(
                GraphNode(
                    id=country_id,
                    canonical_id=country_id,
                    node_type=NodeType.COUNTRY,
                    name=sup.country,
                    aliases=[sup.country],
                    attributes={"region": sup.country},
                )
            )
            countries_added.add(country_id)

        ranking = supp_score_map.get(sup.supplier_id)
        kg.add_node(
            GraphNode(
                id=sup.supplier_id,
                canonical_id=sup.supplier_id,
                node_type=NodeType.SUPPLIER,
                name=sup.name,
                aliases=[sup.name, sup.supplier_id],
                attributes={
                    "tier": sup.tier,
                    "country": sup.country,
                    "category": sup.category,
                    "lead_time_days": sup.lead_time_days,
                    "single_source": sup.single_source,
                    "financial_rating": sup.financial_rating,
                    "reliability_score": sup.reliability_score,
                    "annual_spend_usd": sup.annual_spend_usd,
                    "criticality_score": ranking.criticality_score if ranking else None,
                    "criticality_tier": ranking.criticality_tier if ranking else sup.criticality,
                },
                source_ids=[sup.supplier_id],
            )
        )
        kg.add_edge(
            GraphEdge(
                id=f"EDGE-LOC-{sup.supplier_id}",
                source_id=sup.supplier_id,
                target_id=country_id,
                relationship_type=RelationshipType.LOCATED_IN,
                attributes={"tier": sup.tier},
                evidence_ids=[f"CSV-SUPP-{sup.supplier_id}"],
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                    dataset_name="suppliers.csv",
                    record_id=sup.supplier_id,
                    supporting_text=f"{sup.name} operates in {sup.country} (Tier {sup.tier}).",
                    extraction_method="csv_ingestion",
                    observation_mode="observed",
                ),
                confidence_score=0.98,
            )
        )
        kg.add_edge(
            GraphEdge(
                id=f"EDGE-COMP-DEP-{sup.supplier_id}",
                source_id=company_id,
                target_id=sup.supplier_id,
                relationship_type=RelationshipType.DEPENDS_ON,
                attributes={"annual_spend_usd": sup.annual_spend_usd, "single_source": sup.single_source},
                evidence_ids=[f"CSV-SUPP-{sup.supplier_id}"],
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                    dataset_name="suppliers.csv",
                    record_id=sup.supplier_id,
                    supporting_text=f"Annual procurement spend ${sup.annual_spend_usd:,.0f}.",
                    extraction_method="csv_ingestion",
                    observation_mode="observed",
                ),
                confidence_score=0.97,
            )
        )

    # 4. Components, Inventory Items, and Products
    ops_part_map = (
        {p.part_id: p for p in ops_report.parts_at_stockout_risk}
        if ops_report
        else {}
    )
    products_added = set()
    for item in inv_list:
        part_risk = ops_part_map.get(item.part_id)
        buffer_days = (
            part_risk.days_of_supply
            if part_risk
            else round(item.current_stock_units / item.daily_consumption_units, 1)
            if item.daily_consumption_units > 0
            else 999.0
        )

        # Component Node
        kg.add_node(
            GraphNode(
                id=item.part_id,
                canonical_id=item.part_id,
                node_type=NodeType.COMPONENT,
                name=item.part_name,
                aliases=[item.part_id, item.part_name],
                attributes={
                    "unit_cost_usd": item.unit_cost_usd,
                    "reorder_lead_time_days": item.reorder_lead_time_days,
                    "daily_consumption_units": item.daily_consumption_units,
                    "daily_revenue_impact_usd": item.daily_revenue_impact_usd,
                },
                source_ids=[item.part_id],
            )
        )

        # InventoryItem Node
        inv_id = f"INV-{item.part_id}"
        kg.add_node(
            GraphNode(
                id=inv_id,
                canonical_id=inv_id,
                node_type=NodeType.INVENTORY_ITEM,
                name=f"{item.part_name} Stockpile",
                attributes={
                    "part_id": item.part_id,
                    "current_stock_units": item.current_stock_units,
                    "safety_stock_units": item.safety_stock_units,
                    "daily_consumption_units": item.daily_consumption_units,
                    "buffer_days": buffer_days,
                    "stockout_probability_30d": part_risk.stockout_probability_30d if part_risk else None,
                    "status": part_risk.status if part_risk else "UNKNOWN",
                },
                source_ids=[item.part_id],
            )
        )

        # Product Node
        prod_id = f"PROD-{_slug(item.finished_product)}"
        if prod_id not in products_added:
            kg.add_node(
                GraphNode(
                    id=prod_id,
                    canonical_id=prod_id,
                    node_type=NodeType.PRODUCT,
                    name=item.finished_product,
                    aliases=[item.finished_product],
                    attributes={"daily_revenue_impact_usd": item.daily_revenue_impact_usd},
                )
            )
            products_added.add(prod_id)
            kg.add_edge(
                GraphEdge(
                    id=f"EDGE-{prod_id}-REV",
                    source_id=prod_id,
                    target_id="FIN-REVENUE",
                    relationship_type=RelationshipType.AFFECTS,
                    attributes={"daily_revenue_impact_usd": item.daily_revenue_impact_usd},
                    evidence_ids=[f"CSV-INV-{item.part_id}"],
                    provenance=EdgeProvenance(
                        provenance_type=ProvenanceType.CALCULATED,
                        dataset_name="inventory_operations.csv",
                        record_id=item.part_id,
                        supporting_text=f"{item.finished_product} generates ${item.daily_revenue_impact_usd:,.0f}/day.",
                        extraction_method="OperationalIntelligenceEngine",
                        observation_mode="calculated",
                    ),
                    confidence_score=0.95,
                )
            )

        # Supplier -> Component (SUPPLIES)
        if kg.get_node(item.supplier_id):
            kg.add_edge(
                GraphEdge(
                    id=f"EDGE-SUP-{item.supplier_id}-{item.part_id}",
                    source_id=item.supplier_id,
                    target_id=item.part_id,
                    relationship_type=RelationshipType.SUPPLIES,
                    attributes={"lead_time_days": item.reorder_lead_time_days},
                    evidence_ids=[f"CSV-INV-{item.part_id}"],
                    provenance=EdgeProvenance(
                        provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                        dataset_name="inventory_operations.csv",
                        record_id=item.part_id,
                        supporting_text=f"Supplier {item.supplier_id} supplies {item.part_name}.",
                        extraction_method="csv_ingestion",
                        observation_mode="observed",
                    ),
                    confidence_score=0.98,
                )
            )

        # Component -> InventoryItem (STORED_AT)
        kg.add_edge(
            GraphEdge(
                id=f"EDGE-STORED-{item.part_id}-{inv_id}",
                source_id=item.part_id,
                target_id=inv_id,
                relationship_type=RelationshipType.STORED_AT,
                attributes={"buffer_days": buffer_days},
                evidence_ids=[f"CSV-INV-{item.part_id}"],
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                    dataset_name="inventory_operations.csv",
                    record_id=item.part_id,
                    supporting_text=f"On-hand stock: {item.current_stock_units:,.0f} units ({buffer_days} days).",
                    extraction_method="csv_ingestion",
                    observation_mode="observed",
                ),
                confidence_score=0.98,
            )
        )

        # InventoryItem -> Product (PRODUCES) & Product -> Component (USES_COMPONENT)
        kg.add_edge(
            GraphEdge(
                id=f"EDGE-PROD-{inv_id}-{prod_id}",
                source_id=inv_id,
                target_id=prod_id,
                relationship_type=RelationshipType.PRODUCES,
                attributes={"daily_consumption_units": item.daily_consumption_units},
                evidence_ids=[f"CSV-INV-{item.part_id}"],
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                    dataset_name="inventory_operations.csv",
                    record_id=item.part_id,
                    supporting_text=f"Feeds assembly of {item.finished_product}.",
                    extraction_method="csv_ingestion",
                    observation_mode="observed",
                ),
                confidence_score=0.97,
            )
        )
        kg.add_edge(
            GraphEdge(
                id=f"EDGE-USE-{prod_id}-{item.part_id}",
                source_id=prod_id,
                target_id=item.part_id,
                relationship_type=RelationshipType.USES_COMPONENT,
                attributes={"daily_consumption_units": item.daily_consumption_units},
                evidence_ids=[f"CSV-INV-{item.part_id}"],
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                    dataset_name="inventory_operations.csv",
                    record_id=item.part_id,
                    supporting_text=f"{item.finished_product} consumes {item.part_name}.",
                    extraction_method="csv_ingestion",
                    observation_mode="observed",
                ),
                confidence_score=0.97,
            )
        )

    # 5. Synthetic Disruption Scenarios (Explicitly ASSUMED provenance)
    scenarios_path = SYNTHETIC_DIR / "disruption_scenarios.json"
    if scenarios_path.exists():
        scenarios_data = json.loads(scenarios_path.read_text(encoding="utf-8"))
        for sc_key, sc_val in scenarios_data.items():
            sc_id = f"SCEN-{_slug(sc_key)}"
            kg.add_node(
                GraphNode(
                    id=sc_id,
                    canonical_id=sc_id,
                    node_type=NodeType.SCENARIO,
                    name=sc_val.get("name", sc_key),
                    attributes=sc_val,
                    source_ids=[sc_key],
                )
            )
            supp_id = sc_val.get("supplier_id")
            if supp_id and kg.get_node(supp_id):
                kg.add_edge(
                    GraphEdge(
                        id=f"EDGE-SCEN-{sc_id}-{supp_id}",
                        source_id=sc_id,
                        target_id=supp_id,
                        relationship_type=RelationshipType.AFFECTS,
                        attributes={"disruption_days": sc_val.get("disruption_days")},
                        evidence_ids=[sc_key],
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.ASSUMED,
                            dataset_name="disruption_scenarios.json",
                            record_id=sc_key,
                            supporting_text=sc_val.get("liquidity_impact_description"),
                            extraction_method="synthetic_scenario_definition",
                            observation_mode="assumed",
                        ),
                        confidence_score=0.90,
                    )
                )

    # 6. Phase 4 RAG Evidence Linkage (Source-Supported)
    rag_links = 0
    if include_rag and default_retriever.chunks:
        seen_docs = set()
        for chunk in default_retriever.chunks[:60]:
            doc_node_id = f"DOC-{_slug(chunk.doc_id[:12])}"
            if doc_node_id not in seen_docs:
                kg.add_node(
                    GraphNode(
                        id=doc_node_id,
                        canonical_id=doc_node_id,
                        node_type=NodeType.DOCUMENT,
                        name=chunk.filename,
                        attributes={"source_type": chunk.source_type, "doc_id": chunk.doc_id},
                        source_ids=[chunk.doc_id],
                    )
                )
                seen_docs.add(doc_node_id)

            for mention in chunk.entities_mentioned:
                res = kg.resolver.resolve(mention)
                if res.resolved and res.canonical_id and kg.get_node(res.canonical_id):
                    edge_id = f"EDGE-RAG-{doc_node_id}-{res.canonical_id}"
                    if not kg.get_edge(edge_id):
                        kg.add_edge(
                            GraphEdge(
                                id=edge_id,
                                source_id=doc_node_id,
                                target_id=res.canonical_id,
                                relationship_type=RelationshipType.SUPPORTS,
                                attributes={"page_or_row": chunk.page_or_row},
                                evidence_ids=[chunk.chunk_id],
                                provenance=EdgeProvenance(
                                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                                    evidence_id=chunk.chunk_id,
                                    source_doc_id=chunk.doc_id,
                                    rag_chunk_id=chunk.chunk_id,
                                    supporting_text=chunk.text[:240],
                                    extraction_method="rag_entity_linkage",
                                    observation_mode="observed",
                                ),
                                confidence_score=0.92,
                            )
                        )
                        rag_links += 1

    # 7. Phase 4 External Connector Provenance Linkage
    connector_links = 0
    if include_connectors:
        # Open Supply Hub Facilities -> Suppliers
        osh = CONNECTOR_REGISTRY.get("open-supply-hub")
        if osh:
            for rec in osh.sync("Electronics"):
                fac_id = f"FAC-{rec['os_id']}"
                kg.add_node(
                    GraphNode(
                        id=fac_id,
                        canonical_id=fac_id,
                        node_type=NodeType.FACILITY,
                        name=rec["facility_name"],
                        attributes={
                            "os_id": rec["os_id"],
                            "country": rec["country"],
                            "city": rec["city"],
                            "coordinates": rec.get("coordinates"),
                            "product_type": rec.get("product_type"),
                        },
                        source_ids=[rec["os_id"]],
                    )
                )
                # Resolve supplier from facility name prefix
                fac_prefix = " ".join(rec["facility_name"].split()[:3])
                res = kg.resolver.resolve(fac_prefix, expected_type=NodeType.SUPPLIER, fuzzy_threshold=0.72)
                if not res.resolved:
                    # Try matching by country & product category
                    for sup in supp_list:
                        if sup.name.lower() in rec["facility_name"].lower():
                            res = kg.resolver.resolve(sup.supplier_id)
                            break
                if res.resolved and res.canonical_id:
                    kg.add_edge(
                        GraphEdge(
                            id=f"EDGE-OSH-{res.canonical_id}-{fac_id}",
                            source_id=res.canonical_id,
                            target_id=fac_id,
                            relationship_type=RelationshipType.LOCATED_IN,
                            attributes={"os_id": rec["os_id"]},
                            evidence_ids=[rec["os_id"]],
                            provenance=EdgeProvenance(
                                provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                                connector_source="Open Supply Hub",
                                record_id=rec["os_id"],
                                supporting_text=rec["provenance"],
                                extraction_method="connector_sync",
                                observation_mode="observed",
                            ),
                            confidence_score=0.94,
                        )
                    )
                    connector_links += 1

        # World Bank LPI -> Country Nodes
        wb = CONNECTOR_REGISTRY.get("world-bank")
        if wb:
            for rec in wb.sync("Taiwan"):
                if "Taiwan" in rec.get("country", "") and kg.get_node("COUNTRY-TAIWAN"):
                    kg.update_node(
                        "COUNTRY-TAIWAN",
                        attributes={"lpi_score": rec.get("value"), "lpi_year": rec.get("year")},
                        source_ids=[rec.get("indicator_code", "")],
                    )
                    connector_links += 1

        # SEC EDGAR -> Company
        sec = CONNECTOR_REGISTRY.get("sec-edgar")
        if sec:
            for idx, rec in enumerate(sec.sync(fin_input.entity_name)):
                acc = rec.get("accession_number", f"SEC-{idx}")
                doc_id = f"DOC-SEC-{_slug(acc)}"
                kg.add_node(
                    GraphNode(
                        id=doc_id,
                        canonical_id=doc_id,
                        node_type=NodeType.DOCUMENT,
                        name=f"SEC {rec.get('form', '10-K')} ({rec.get('filing_date', '')})",
                        attributes=rec,
                        source_ids=[acc],
                    )
                )
                kg.add_edge(
                    GraphEdge(
                        id=f"EDGE-SEC-{doc_id}",
                        source_id=doc_id,
                        target_id=company_id,
                        relationship_type=RelationshipType.SUPPORTS,
                        attributes={"form": rec.get("form")},
                        evidence_ids=[acc],
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            connector_source="SEC EDGAR",
                            record_id=acc,
                            supporting_text=rec.get("provenance"),
                            extraction_method="connector_sync",
                            observation_mode="observed",
                        ),
                        confidence_score=0.95,
                    )
                )
                connector_links += 1

    persisted_path = kg.save() if persist else None
    stats = kg.get_statistics()
    status = GraphBuildStatus(
        status="BUILT",
        nodes_created=stats.total_nodes,
        edges_created=stats.total_edges,
        suppliers_indexed=len(supp_list),
        components_indexed=len(inv_list),
        rag_links_created=rag_links,
        connector_links_created=connector_links,
        persisted_path=persisted_path,
    )
    kg.last_build_status = status.model_dump()
    return status


# Global managed singleton knowledge graph engine (Demo workspace only)
default_graph_engine = KnowledgeGraphEngine()

# Per-company isolated knowledge graph engines
_COMPANY_GRAPH_ENGINES: Dict[str, KnowledgeGraphEngine] = {}


def get_graph_engine() -> KnowledgeGraphEngine:
    """Return the managed singleton Demo knowledge graph engine, building it once if empty."""
    if not default_graph_engine._nodes:
        build_knowledge_graph(default_graph_engine, persist=False)
    return default_graph_engine


def build_company_knowledge_graph(
    db: Any,
    company: Any,
    engine: Optional[KnowledgeGraphEngine] = None,
    include_rag: bool = True,
    persist: bool = True,
) -> GraphBuildStatus:
    """Build a strictly isolated knowledge graph from a REAL company's uploaded tables & RAG chunks.

    NEVER creates COMP-APEX, loads synthetic disruption_scenarios.json, or calls external mock connectors.
    """
    from backend.app.core.company_data import (
        load_company_financial_data,
        load_company_inventory_data,
        load_company_links_data,
        load_company_suppliers_data,
    )

    kg = engine or _COMPANY_GRAPH_ENGINES.get(company.id) or KnowledgeGraphEngine(
        storage=JsonGraphStorageBackend(Path("data/graphs") / f"{company.id}.json")
    )
    kg.clear()

    fin_input, fin_sources, currency, _ = load_company_financial_data(db, company)
    supp_list, _, _, _ = load_company_suppliers_data(db, company)
    inv_list, _, _, _ = load_company_inventory_data(db, company)
    links = load_company_links_data(db, company)

    # Also include raw SQL supplier/inventory rows missing calc fields so graph still reflects uploaded entities
    from backend.app.models.investigation import CompanyInventory, CompanySupplier

    raw_supps = db.query(CompanySupplier).filter(CompanySupplier.company_id == company.id).all()
    raw_invs = db.query(CompanyInventory).filter(CompanyInventory.company_id == company.id).all()

    supp_report = SupplierRiskEngine.analyze(supp_list) if supp_list else None
    ops_report = OperationalIntelligenceEngine.analyze(inv_list) if inv_list else None
    fin_report = (
        FinancialIntelligenceEngine.analyze(fin_input, strict_missing=True, source_meta=fin_sources, currency=currency)
        if fin_input
        else None
    )

    comp_id = f"COMP-{_slug(company.slug or company.id)[:24]}"
    kg.add_node(
        GraphNode(
            id=comp_id,
            canonical_id=comp_id,
            node_type=NodeType.COMPANY,
            name=company.name,
            aliases=[company.name],
            attributes={
                "company_id": company.id,
                "currency": currency,
                "period": fin_input.period if fin_input else None,
                "revenue_usd": fin_input.revenue if fin_input else None,
                "composite_risk_score": fin_report.composite_financial_risk_score if fin_report else None,
                "risk_level": fin_report.risk_level if fin_report else "CANNOT_CALCULATE",
            },
            source_ids=[s.get("filename", "") for s in fin_sources if s.get("filename")],
        )
    )

    # Financial nodes strictly if financials uploaded
    if fin_input and fin_report:
        fin_nodes = [
            ("FIN-REVENUE", f"{company.name} Revenue", {"value_usd": fin_input.revenue, "period": fin_input.period, "currency": currency}),
            ("FIN-WORKING-CAPITAL", "Working Capital", {"value_usd": fin_report.liquidity.working_capital.value, "current_ratio": fin_report.liquidity.current_ratio.value, "currency": currency}),
            ("FIN-CASH-FLOW", "Cash & Operating Liquidity", {"cash_balance_usd": fin_input.cash_and_equivalents, "operating_cash_flow_usd": fin_input.operating_cash_flow, "currency": currency}),
        ]
        for fid, fname, fattrs in fin_nodes:
            kg.add_node(
                GraphNode(
                    id=fid,
                    canonical_id=fid,
                    node_type=NodeType.FINANCIAL_METRIC,
                    name=fname,
                    attributes=fattrs,
                    source_ids=[s.get("filename", "") for s in fin_sources],
                )
            )
        for eid, src, tgt, rel, desc in [
            ("EDGE-COMP-REV", comp_id, "FIN-REVENUE", RelationshipType.DEPENDS_ON, "Company revenue"),
            ("EDGE-REV-WC", "FIN-REVENUE", "FIN-WORKING-CAPITAL", RelationshipType.AFFECTS, "Revenue supports working capital"),
            ("EDGE-WC-CASH", "FIN-WORKING-CAPITAL", "FIN-CASH-FLOW", RelationshipType.AFFECTS, "Working capital supports cash liquidity"),
        ]:
            kg.add_edge(
                GraphEdge(
                    id=eid,
                    source_id=src,
                    target_id=tgt,
                    relationship_type=rel,
                    attributes={"company_id": company.id},
                    provenance=EdgeProvenance(
                        provenance_type=ProvenanceType.CALCULATED,
                        dataset_name=fin_sources[0]["filename"] if fin_sources else "financials",
                        record_id=fin_sources[0]["page_or_row"] if fin_sources else fin_input.period,
                        supporting_text=desc,
                        extraction_method="FinancialIntelligenceEngine",
                        observation_mode="calculated",
                    ),
                    confidence_score=0.95,
                )
            )

    supp_rank_map = {s.supplier_id: s for s in supp_report.supplier_rankings} if supp_report else {}
    countries_added = set()
    for sup in raw_supps:
        ranking = supp_rank_map.get(sup.supplier_id)
        kg.add_node(
            GraphNode(
                id=sup.supplier_id,
                canonical_id=sup.supplier_id,
                node_type=NodeType.SUPPLIER,
                name=sup.name,
                aliases=[sup.name, sup.supplier_id],
                attributes={
                    "company_id": company.id,
                    "country": sup.country,
                    "category": sup.category,
                    "tier": sup.tier,
                    "lead_time_days": sup.lead_time_days,
                    "single_source": sup.single_source,
                    "reliability_score": sup.reliability_score,
                    "annual_spend_usd": sup.annual_spend,
                    "currency": sup.currency,
                    "criticality_score": ranking.criticality_score if ranking else None,
                    "criticality_tier": ranking.criticality_tier if ranking else None,
                    "source_file": sup.source_filename,
                    "source_row": sup.source_row,
                    "uploaded": True,
                },
                source_ids=[sup.source_id] if sup.source_id else [],
            )
        )
        kg.add_edge(
            GraphEdge(
                id=f"EDGE-COMP-DEP-{sup.supplier_id}",
                source_id=comp_id,
                target_id=sup.supplier_id,
                relationship_type=RelationshipType.DEPENDS_ON,
                attributes={"company_id": company.id, "annual_spend": sup.annual_spend},
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                    dataset_name=sup.source_filename or "suppliers",
                    record_id=sup.source_row or sup.supplier_id,
                    supporting_text=f"Supplier {sup.name} ({sup.supplier_id})",
                    extraction_method="company_dataset_upload",
                    observation_mode="observed",
                ),
                confidence_score=0.97,
            )
        )
        if sup.country:
            cid = f"COUNTRY-{_slug(sup.country)}"
            if cid not in countries_added:
                kg.add_node(GraphNode(id=cid, canonical_id=cid, node_type=NodeType.COUNTRY, name=sup.country, attributes={"region": sup.country}))
                countries_added.add(cid)
            kg.add_edge(
                GraphEdge(
                    id=f"EDGE-LOC-{sup.supplier_id}",
                    source_id=sup.supplier_id,
                    target_id=cid,
                    relationship_type=RelationshipType.LOCATED_IN,
                    provenance=EdgeProvenance(
                        provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                        dataset_name=sup.source_filename or "suppliers",
                        record_id=sup.source_row or sup.supplier_id,
                        supporting_text=f"{sup.name} located in {sup.country}.",
                        extraction_method="company_dataset_upload",
                        observation_mode="observed",
                    ),
                    confidence_score=0.97,
                )
            )

    ops_part_map = {p.part_id: p for p in ops_report.parts_at_stockout_risk} if ops_report else {}
    products_added = set()
    for inv in raw_invs:
        part_risk = ops_part_map.get(inv.part_id)
        buffer_days = (
            part_risk.days_of_supply
            if part_risk
            else (
                round(inv.current_stock_units / inv.daily_consumption_units, 1)
                if inv.current_stock_units is not None and inv.daily_consumption_units and inv.daily_consumption_units > 0
                else None
            )
        )
        kg.add_node(
            GraphNode(
                id=inv.part_id,
                canonical_id=inv.part_id,
                node_type=NodeType.COMPONENT,
                name=inv.part_name,
                aliases=[inv.part_id, inv.part_name],
                attributes={
                    "company_id": company.id,
                    "unit_cost_usd": inv.unit_cost,
                    "reorder_lead_time_days": inv.reorder_lead_time_days,
                    "daily_consumption_units": inv.daily_consumption_units,
                    "daily_revenue_impact_usd": inv.daily_revenue_impact,
                    "unit_of_measure": inv.unit_of_measure,
                    "source_file": inv.source_filename,
                    "source_row": inv.source_row,
                    "uploaded": True,
                },
                source_ids=[inv.source_id] if inv.source_id else [],
            )
        )
        inv_id = f"INV-{inv.part_id}"
        kg.add_node(
            GraphNode(
                id=inv_id,
                canonical_id=inv_id,
                node_type=NodeType.INVENTORY_ITEM,
                name=f"{inv.part_name} Stock",
                attributes={
                    "company_id": company.id,
                    "part_id": inv.part_id,
                    "current_stock_units": inv.current_stock_units,
                    "safety_stock_units": inv.safety_stock_units,
                    "buffer_days": buffer_days,
                    "status": part_risk.status if part_risk else "CANNOT_CALCULATE",
                    "source_file": inv.source_filename,
                    "source_row": inv.source_row,
                    "uploaded": True,
                },
                source_ids=[inv.source_id] if inv.source_id else [],
            )
        )
        kg.add_edge(
            GraphEdge(
                id=f"EDGE-STORED-{inv.part_id}-{inv_id}",
                source_id=inv.part_id,
                target_id=inv_id,
                relationship_type=RelationshipType.STORED_AT,
                attributes={"buffer_days": buffer_days},
                provenance=EdgeProvenance(
                    provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                    dataset_name=inv.source_filename or "inventory",
                    record_id=inv.source_row or inv.part_id,
                    supporting_text=f"Stock record for {inv.part_name}",
                    extraction_method="company_dataset_upload",
                    observation_mode="observed",
                ),
                confidence_score=0.97,
            )
        )
        if inv.supplier_id and kg.get_node(inv.supplier_id):
            eid = f"EDGE-SUP-{inv.supplier_id}-{inv.part_id}"
            if not kg.get_edge(eid):
                kg.add_edge(
                    GraphEdge(
                        id=eid,
                        source_id=inv.supplier_id,
                        target_id=inv.part_id,
                        relationship_type=RelationshipType.SUPPLIES,
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            dataset_name=inv.source_filename or "inventory",
                            record_id=inv.source_row or inv.part_id,
                            supporting_text=f"{inv.supplier_id} supplies {inv.part_id}",
                            extraction_method="company_dataset_upload",
                            observation_mode="observed",
                        ),
                        confidence_score=0.97,
                    )
                )
        if inv.finished_product:
            prod_id = f"PROD-{_slug(inv.finished_product)}"
            if prod_id not in products_added:
                kg.add_node(
                    GraphNode(
                        id=prod_id,
                        canonical_id=prod_id,
                        node_type=NodeType.PRODUCT,
                        name=inv.finished_product,
                        attributes={"daily_revenue_impact_usd": inv.daily_revenue_impact, "uploaded": True},
                    )
                )
                products_added.add(prod_id)
                if kg.get_node("FIN-REVENUE"):
                    kg.add_edge(
                        GraphEdge(
                            id=f"EDGE-{prod_id}-REV",
                            source_id=prod_id,
                            target_id="FIN-REVENUE",
                            relationship_type=RelationshipType.AFFECTS,
                            provenance=EdgeProvenance(
                                provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                                dataset_name=inv.source_filename or "inventory",
                                record_id=inv.source_row or inv.part_id,
                                supporting_text=f"{inv.finished_product} impacts revenue",
                                extraction_method="company_dataset_upload",
                                observation_mode="observed",
                            ),
                            confidence_score=0.95,
                        )
                    )
            eid_p = f"EDGE-PROD-{inv_id}-{prod_id}"
            if not kg.get_edge(eid_p):
                kg.add_edge(
                    GraphEdge(
                        id=eid_p,
                        source_id=inv_id,
                        target_id=prod_id,
                        relationship_type=RelationshipType.PRODUCES,
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            dataset_name=inv.source_filename or "inventory",
                            record_id=inv.source_row or inv.part_id,
                            supporting_text=f"{inv.part_name} builds {inv.finished_product}",
                            extraction_method="company_dataset_upload",
                            observation_mode="observed",
                        ),
                        confidence_score=0.96,
                    )
                )

    # Explicit Supply Link file edges (Supplier -> Part -> Product)
    for lk in links:
        prod_id = f"PROD-{_slug(lk.product_name)}"
        if prod_id not in products_added:
            kg.add_node(
                GraphNode(
                    id=prod_id,
                    canonical_id=prod_id,
                    node_type=NodeType.PRODUCT,
                    name=lk.product_name,
                    attributes={"daily_revenue_impact_usd": lk.daily_revenue_impact, "source_file": lk.source_filename, "source_row": lk.source_row, "uploaded": True},
                    source_ids=[lk.source_id] if lk.source_id else [],
                )
            )
            products_added.add(prod_id)
            if kg.get_node("FIN-REVENUE"):
                kg.add_edge(
                    GraphEdge(
                        id=f"EDGE-{prod_id}-REV",
                        source_id=prod_id,
                        target_id="FIN-REVENUE",
                        relationship_type=RelationshipType.AFFECTS,
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            dataset_name=lk.source_filename or "links",
                            record_id=lk.source_row or prod_id,
                            supporting_text=f"{lk.product_name} revenue linkage",
                            extraction_method="company_link_upload",
                            observation_mode="observed",
                        ),
                        confidence_score=0.96,
                    )
                )
        if kg.get_node(lk.supplier_id) and kg.get_node(lk.part_id):
            eid_s = f"EDGE-SUP-{lk.supplier_id}-{lk.part_id}"
            if not kg.get_edge(eid_s):
                kg.add_edge(
                    GraphEdge(
                        id=eid_s,
                        source_id=lk.supplier_id,
                        target_id=lk.part_id,
                        relationship_type=RelationshipType.SUPPLIES,
                        attributes={"allocation_pct": lk.allocation_pct, "lead_time_days": lk.lead_time_days},
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            dataset_name=lk.source_filename or "links",
                            record_id=lk.source_row or eid_s,
                            supporting_text=f"{lk.supplier_id} -> {lk.part_id}",
                            extraction_method="company_link_upload",
                            observation_mode="observed",
                        ),
                        confidence_score=0.98,
                    )
                )
        inv_id = f"INV-{lk.part_id}"
        src_for_prod = inv_id if kg.get_node(inv_id) else lk.part_id
        if kg.get_node(src_for_prod):
            eid_l = f"EDGE-PROD-{src_for_prod}-{prod_id}"
            if not kg.get_edge(eid_l):
                kg.add_edge(
                    GraphEdge(
                        id=eid_l,
                        source_id=src_for_prod,
                        target_id=prod_id,
                        relationship_type=RelationshipType.PRODUCES,
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            dataset_name=lk.source_filename or "links",
                            record_id=lk.source_row or eid_l,
                            supporting_text=f"{lk.part_id} -> {lk.product_name}",
                            extraction_method="company_link_upload",
                            observation_mode="observed",
                        ),
                        confidence_score=0.98,
                    )
                )

    # Company-only RAG document linkage
    rag_links = 0
    if include_rag and default_retriever.chunks:
        seen_docs = set()
        for chunk in default_retriever.chunks:
            chunk_comp = chunk.company_id or (chunk.metadata or {}).get("company_id")
            if chunk_comp != company.id:
                continue
            doc_node_id = f"DOC-{_slug(chunk.doc_id[:12])}"
            if doc_node_id not in seen_docs:
                kg.add_node(
                    GraphNode(
                        id=doc_node_id,
                        canonical_id=doc_node_id,
                        node_type=NodeType.DOCUMENT,
                        name=chunk.filename,
                        attributes={"source_type": chunk.source_type, "doc_id": chunk.doc_id, "uploaded": True},
                        source_ids=[chunk.doc_id],
                    )
                )
                seen_docs.add(doc_node_id)
                kg.add_edge(
                    GraphEdge(
                        id=f"EDGE-RAG-{doc_node_id}-{comp_id}",
                        source_id=doc_node_id,
                        target_id=comp_id,
                        relationship_type=RelationshipType.SUPPORTS,
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            source_doc_id=chunk.doc_id,
                            rag_chunk_id=chunk.chunk_id,
                            supporting_text=chunk.text[:240],
                            extraction_method="company_rag_linkage",
                            observation_mode="observed",
                        ),
                        confidence_score=0.92,
                    )
                )
                rag_links += 1

    persisted_path = kg.save() if persist else None
    _COMPANY_GRAPH_ENGINES[company.id] = kg
    stats = kg.get_statistics()
    status = GraphBuildStatus(
        status="BUILT",
        nodes_created=stats.total_nodes,
        edges_created=stats.total_edges,
        suppliers_indexed=len(raw_supps),
        components_indexed=len(raw_invs),
        rag_links_created=rag_links,
        connector_links_created=0,
        persisted_path=persisted_path,
    )
    kg.last_build_status = status.model_dump()
    return status


def get_company_graph_engine(db: Any, company: Any) -> KnowledgeGraphEngine:
    """Return the isolated knowledge graph for the active company workspace."""
    if company is None or not hasattr(company, "is_demo") or getattr(company, "is_demo", False):
        return get_graph_engine()
    kg = _COMPANY_GRAPH_ENGINES.get(company.id)
    if kg is None:
        kg = KnowledgeGraphEngine(
            storage=JsonGraphStorageBackend(Path("data/graphs") / f"{company.id}.json")
        )
        _COMPANY_GRAPH_ENGINES[company.id] = kg
    build_company_knowledge_graph(db, company, engine=kg, persist=False)
    return kg
