from typing import Dict, Any, List, Optional
import networkx as nx
from backend.app.schemas.analytics import (
    PropagationHop,
    CrossDomainPropagationResult,
)


class CrossDomainPropagationEngine:
    """Graph-based cross-domain risk propagation engine tracing operational shocks through to financial exposure."""

    def __init__(self):
        self.graph = nx.DiGraph()
        self._build_default_topology()

    def _build_default_topology(self):
        """Construct standard enterprise dependency graph using NetworkX."""
        # 1. Supplier Nodes
        self.graph.add_node(
            "SUP-001",
            type="SUPPLIER",
            name="Pacific Silicon Foundry",
            country="Taiwan",
            tier=1,
            single_source=True,
        )
        self.graph.add_node(
            "SUP-005",
            type="SUPPLIER",
            name="Dongguan Lithium Cell Co",
            country="China",
            tier=1,
            single_source=True,
        )

        # 2. Material / Component Nodes
        self.graph.add_node(
            "PART-MCU-88",
            type="MATERIAL",
            name="Edge AI Microcontroller 5nm",
            lead_time_days=45,
            unit_cost=145.0,
        )
        self.graph.add_node(
            "PART-BAT-50",
            type="MATERIAL",
            name="Graphene Reinforced Cell 5000mAh",
            lead_time_days=28,
            unit_cost=42.0,
        )

        # 3. Inventory Buffer Nodes
        self.graph.add_node(
            "INV-MCU",
            type="INVENTORY",
            name="Microcontroller Inventory Stockpile",
            stock_units=22500,
            daily_burn=750,
            buffer_days=30.0,
        )
        self.graph.add_node(
            "INV-BAT",
            type="INVENTORY",
            name="Battery Pack Stockpile",
            stock_units=14400,
            daily_burn=800,
            buffer_days=18.0,
        )

        # 4. Production Assembly Nodes
        self.graph.add_node(
            "PROD-PROX",
            type="PRODUCTION",
            name="Apex Neural Pro X Assembly Line",
            daily_capacity=750,
            finished_product="Apex Neural Pro X",
        )

        # 5. Financial Exposure Nodes
        self.graph.add_node(
            "FIN-REV-PROX",
            type="REVENUE",
            name="Neural Pro X Commercial Revenue",
            daily_revenue=1250000.0,
        )
        self.graph.add_node(
            "FIN-CASH-FLOW",
            type="CASH_FLOW",
            name="Corporate Operating Liquidity",
            reserve_balance=49000000.0,
        )
        self.graph.add_node(
            "FIN-COVENANT",
            type="COVENANT",
            name="Syndicated Debt Covenant (Quick Ratio >= 1.0)",
            threshold=1.0,
        )

        # Directed Edges (Dependency Flow)
        # SUP-001 Path
        self.graph.add_edge("SUP-001", "PART-MCU-88", relation="FABRICATES")
        self.graph.add_edge("PART-MCU-88", "INV-MCU", relation="STOCKS")
        self.graph.add_edge("INV-MCU", "PROD-PROX", relation="FEEDS_LINE")
        self.graph.add_edge("PROD-PROX", "FIN-REV-PROX", relation="GENERATES")
        self.graph.add_edge("FIN-REV-PROX", "FIN-CASH-FLOW", relation="FUNDS")
        self.graph.add_edge("FIN-CASH-FLOW", "FIN-COVENANT", relation="GUARANTEES")

        # SUP-005 Path
        self.graph.add_edge("SUP-005", "PART-BAT-50", relation="FABRICATES")
        self.graph.add_edge("PART-BAT-50", "INV-BAT", relation="STOCKS")
        self.graph.add_edge("INV-BAT", "PROD-PROX", relation="FEEDS_LINE")

    def trace_disruption(
        self,
        supplier_id: str = "SUP-001",
        disruption_days: int = 45,
    ) -> CrossDomainPropagationResult:
        """Trace a disruption event through the knowledge graph from supplier shock to financial exposure."""
        if supplier_id not in self.graph:
            # Fallback to SUP-001 if unknown
            supplier_id = "SUP-001"

        supp_node = self.graph.nodes[supplier_id]
        supp_name = supp_node.get("name", "Unknown Supplier")

        # Find paths from supplier to financial endpoints
        hops: List[PropagationHop] = []
        hop_idx = 1

        # Hop 1: Supplier Disruption
        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="SUPPLIER",
                entity_id=supplier_id,
                entity_name=supp_name,
                metric_impact=f"Operational halt for {disruption_days} days",
                quantitative_delta=f"{disruption_days} days outage",
                confidence=0.98,
                explanation=f"{supp_name} ({supp_node.get('country', 'Global')}) experiences a total facility halt with zero inbound shipments.",
            )
        )
        hop_idx += 1

        # Determine connected material
        materials = [tgt for _, tgt in self.graph.out_edges(supplier_id)]
        mat_id = materials[0] if materials else "PART-MCU-88"
        mat_node = self.graph.nodes[mat_id]

        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="MATERIAL",
                entity_id=mat_id,
                entity_name=mat_node.get("name", "Component"),
                metric_impact=f"Pipeline inbound stoppage of {mat_node.get('name')}",
                quantitative_delta=f"Lead time: {mat_node.get('lead_time_days', 45)} days",
                confidence=0.96,
                explanation=f"Shipment of {mat_node.get('name')} ceases; unfulfilled purchase orders accumulate.",
            )
        )
        hop_idx += 1

        # Determine connected inventory
        inventories = [tgt for _, tgt in self.graph.out_edges(mat_id)]
        inv_id = inventories[0] if inventories else "INV-MCU"
        inv_node = self.graph.nodes[inv_id]
        buffer_days = inv_node.get("buffer_days", 30.0)
        stock_units = inv_node.get("stock_units", 22500)

        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="INVENTORY",
                entity_id=inv_id,
                entity_name=inv_node.get("name", "Stockpile"),
                metric_impact=f"Depletion of safety buffer in {buffer_days:.0f} days",
                quantitative_delta=f"{stock_units:,} units available ({buffer_days:.0f} days)",
                confidence=0.95,
                explanation=f"Factory consumes on-hand inventory at daily rate; buffer exhausted on Day {buffer_days:.0f}.",
            )
        )
        hop_idx += 1

        # Calculate production downtime
        downtime_days = max(0.0, float(disruption_days) - buffer_days)
        prod_node = self.graph.nodes["PROD-PROX"]

        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="PRODUCTION",
                entity_id="PROD-PROX",
                entity_name=prod_node.get("name"),
                metric_impact=f"Assembly line starvation for {downtime_days:.0f} days",
                quantitative_delta=f"{downtime_days:.0f} days downtime",
                confidence=0.94,
                explanation=f"Critical component stockout forces complete assembly halt for {prod_node.get('finished_product')}.",
            )
        )
        hop_idx += 1

        # Revenue impact
        rev_node = self.graph.nodes["FIN-REV-PROX"]
        daily_rev = rev_node.get("daily_revenue", 1250000.0)
        total_rev_loss = round(downtime_days * daily_rev, 2)

        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="REVENUE",
                entity_id="FIN-REV-PROX",
                entity_name=rev_node.get("name"),
                metric_impact=f"Unrealized product revenue of ${total_rev_loss:,.2f}",
                quantitative_delta=f"-${total_rev_loss:,.2f}",
                confidence=0.93,
                explanation=f"Production stoppage directly translates into ${daily_rev:,.0f}/day in unfulfilled customer orders.",
            )
        )
        hop_idx += 1

        # Cash flow impact
        cash_node = self.graph.nodes["FIN-CASH-FLOW"]
        operating_cash_drain = round(total_rev_loss * 0.25, 2)

        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="CASH_FLOW",
                entity_id="FIN-CASH-FLOW",
                entity_name=cash_node.get("name"),
                metric_impact="Working capital contraction & fixed overhead cash drain",
                quantitative_delta=f"-${operating_cash_drain:,.2f} liquidity drain",
                confidence=0.91,
                explanation="Fixed manufacturing payroll and overhead continue during assembly shutdown, eroding cash reserves.",
            )
        )
        hop_idx += 1

        # Covenant impact
        covenant_node = self.graph.nodes["FIN-COVENANT"]
        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="COVENANT",
                entity_id="FIN-COVENANT",
                entity_name=covenant_node.get("name"),
                metric_impact="Elevated credit distress & technical covenant compliance risk",
                quantitative_delta="Quick ratio compressed toward 1.0 limit",
                confidence=0.89,
                explanation="Cash depletion directly impairs liquidity covenants, creating risk of lending facility acceleration.",
            )
        )

        root_summary = (
            f"Cross-Domain Risk Propagation: A {disruption_days}-day outage at {supp_name} "
            f"depletes {mat_node.get('name')} in {buffer_days:.0f} days, producing {downtime_days:.0f} days "
            f"of production downtime, ${total_rev_loss:,.2f} in lost revenue, and cash pressure on credit covenants."
        )

        return CrossDomainPropagationResult(
            origin_supplier_id=supplier_id,
            origin_supplier_name=supp_name,
            trigger_event=f"Facility disruption of {disruption_days} days",
            propagation_chain=hops,
            total_financial_exposure_usd=total_rev_loss,
            impacted_products=[prod_node.get("finished_product", "Apex Neural Pro X")],
            root_cause_summary=root_summary,
        )
