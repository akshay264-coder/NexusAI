from typing import List, Optional
from backend.app.graph.engine import KnowledgeGraphEngine
from backend.app.schemas.analytics import (
    CrossDomainPropagationResult,
    PropagationHop,
)
from backend.app.schemas.graph import NodeType, RelationshipType, TraversalRequest


class CrossDomainPropagationEngine:
    """Graph-based cross-domain risk propagation engine tracing operational shocks through to financial exposure."""

    def __init__(self, graph_engine: Optional[KnowledgeGraphEngine] = None):
        if graph_engine is None:
            from backend.app.graph.builder import get_graph_engine
            graph_engine = get_graph_engine()
        self.graph_engine = graph_engine

    def trace_disruption(
        self,
        supplier_id: str = "SUP-001",
        disruption_days: int = 45,
        alternative_supplier_available: bool = False,
        alternative_lead_time_delay_days: int = 0,
    ) -> CrossDomainPropagationResult:
        """Trace a disruption event through the shared knowledge graph from supplier shock to financial exposure."""
        supp_node = self.graph_engine.get_node(supplier_id)
        if not supp_node or supp_node.node_type != NodeType.SUPPLIER:
            return CrossDomainPropagationResult(
                origin_supplier_id=supplier_id,
                origin_supplier_name="Unresolved Entity",
                found=False,
                trigger_event=f"Facility disruption of {disruption_days} days",
                propagation_chain=[],
                total_financial_exposure_usd=0.0,
                impacted_products=[],
                impacted_components=[],
                root_cause_summary=f"Supplier '{supplier_id}' was not found in the knowledge graph.",
                missing_inputs=[f"Canonical supplier node for '{supplier_id}'"],
            )

        missing_inputs: List[str] = []
        assumptions: List[str] = [
            "Fixed manufacturing overhead drain estimated at 25% of unrealized product revenue.",
        ]
        if alternative_supplier_available:
            assumptions.append(
                f"Alternative supplier transition adds {alternative_lead_time_delay_days} day(s) of delay beyond existing buffer."
            )

        traversal = self.graph_engine.traverse(
            TraversalRequest(
                start_entity_id=supp_node.id,
                direction="downstream",
                max_depth=7,
                relationship_types=[
                    RelationshipType.SUPPLIES,
                    RelationshipType.STORED_AT,
                    RelationshipType.PRODUCES,
                    RelationshipType.AFFECTS,
                ],
                limit_paths=20,
            )
        )

        # Collect downstream nodes by type from actual graph traversal
        components = [n for n in traversal.reachable_nodes if n.node_type == NodeType.COMPONENT]
        inventories = [n for n in traversal.reachable_nodes if n.node_type == NodeType.INVENTORY_ITEM]
        products = [n for n in traversal.reachable_nodes if n.node_type == NodeType.PRODUCT]

        if not components:
            missing_inputs.append(f"No downstream component nodes linked to {supp_node.id}.")
        if not inventories:
            missing_inputs.append(f"No inventory buffer records linked to {supp_node.id} components.")
        if not products:
            missing_inputs.append(f"No finished product nodes linked to {supp_node.id} inventory.")

        hops: List[PropagationHop] = []
        hop_idx = 1

        # Hop 1: Supplier Disruption
        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="SUPPLIER",
                entity_id=supp_node.id,
                entity_name=supp_node.name,
                metric_impact=f"Operational halt for {disruption_days} days",
                quantitative_delta=f"{disruption_days} days outage",
                confidence=0.98,
                explanation=(
                    f"{supp_node.name} ({supp_node.attributes.get('country', 'Global')}) "
                    "experiences a facility halt with zero inbound shipments."
                ),
                provenance_type="ASSUMED",
                evidence_ids=list(supp_node.source_ids),
            )
        )
        hop_idx += 1

        # Hop 2: Component / Material Shortage
        if components:
            comp_node = components[0]
            lead_time = comp_node.attributes.get("reorder_lead_time_days", supp_node.attributes.get("lead_time_days", 30))
            comp_names = ", ".join(c.name for c in components)
            hops.append(
                PropagationHop(
                    hop_order=hop_idx,
                    domain="MATERIAL",
                    entity_id=comp_node.id,
                    entity_name=comp_node.name,
                    metric_impact=f"Inbound stoppage of {comp_names}",
                    quantitative_delta=f"Lead time: {lead_time} days ({len(components)} component(s))",
                    confidence=0.96,
                    explanation=f"Shipment of {comp_names} ceases; unfulfilled purchase orders accumulate.",
                    provenance_type="SOURCE_SUPPORTED",
                    evidence_ids=[c.id for c in components],
                )
            )
            hop_idx += 1

        # Hop 3: Inventory Buffer Depletion
        if inventories:
            inv_node = min(inventories, key=lambda n: float(n.attributes.get("buffer_days", 999.0)))
            buffer_days = float(inv_node.attributes.get("buffer_days", 30.0))
            stock_units = float(inv_node.attributes.get("current_stock_units", 0.0))
            hops.append(
                PropagationHop(
                    hop_order=hop_idx,
                    domain="INVENTORY",
                    entity_id=inv_node.id,
                    entity_name=inv_node.name,
                    metric_impact=f"Depletion of safety buffer in {buffer_days:.0f} days",
                    quantitative_delta=f"{stock_units:,.0f} units available ({buffer_days:.0f} days)",
                    confidence=0.95,
                    explanation=f"Assembly consumes on-hand stock until exhaustion on Day {buffer_days:.0f}.",
                    provenance_type="CALCULATED",
                    evidence_ids=[inv_node.id],
                )
            )
            hop_idx += 1
        else:
            buffer_days = 0.0
            assumptions.append("Assumed 0-day inventory buffer due to missing inventory record.")

        # Hop 4: Production Downtime
        if alternative_supplier_available:
            effective_delay = buffer_days + float(alternative_lead_time_delay_days)
            downtime_days = max(0.0, min(float(disruption_days), effective_delay) - buffer_days)
        else:
            downtime_days = max(0.0, float(disruption_days) - buffer_days)

        impacted_product_names = [p.name for p in products] if products else ["Unmapped Finished Product"]
        prod_entity = products[0] if products else supp_node
        daily_rev = float(
            components[0].attributes.get("daily_revenue_impact_usd", 0.0)
            if components
            else (products[0].attributes.get("daily_revenue_impact_usd", 0.0) if products else 0.0)
        )

        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="PRODUCTION",
                entity_id=prod_entity.id if products else "PROD-UNMAPPED",
                entity_name=impacted_product_names[0],
                metric_impact=f"Assembly line starvation for {downtime_days:.0f} days",
                quantitative_delta=f"{downtime_days:.0f} days downtime",
                confidence=0.94 if products else 0.70,
                explanation=f"Critical component stockout forces assembly slowdown/halt for {', '.join(impacted_product_names)}.",
                provenance_type="CALCULATED",
                evidence_ids=[p.id for p in products],
            )
        )
        hop_idx += 1

        # Hop 5: Revenue Exposure
        rev_node = self.graph_engine.get_node("FIN-REVENUE")
        total_rev_loss = round(downtime_days * daily_rev, 2)
        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="REVENUE",
                entity_id=rev_node.id if rev_node else "FIN-REVENUE",
                entity_name=rev_node.name if rev_node else "Corporate Revenue",
                metric_impact=f"Unrealized product revenue of ${total_rev_loss:,.2f}",
                quantitative_delta=f"-${total_rev_loss:,.2f}",
                confidence=0.93 if daily_rev > 0 else 0.65,
                explanation=f"Production stoppage translates into ${daily_rev:,.0f}/day in unfulfilled customer orders.",
                provenance_type="CALCULATED",
                evidence_ids=[rev_node.id] if rev_node else [],
            )
        )
        hop_idx += 1

        # Hop 6: Cash Flow Impact
        cash_node = self.graph_engine.get_node("FIN-CASH-FLOW")
        operating_cash_drain = round(total_rev_loss * 0.25, 2)
        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="CASH_FLOW",
                entity_id=cash_node.id if cash_node else "FIN-CASH-FLOW",
                entity_name=cash_node.name if cash_node else "Corporate Operating Liquidity",
                metric_impact="Working capital contraction & fixed overhead cash drain",
                quantitative_delta=f"-${operating_cash_drain:,.2f} liquidity drain",
                confidence=0.91,
                explanation="Fixed manufacturing payroll and overhead continue during assembly shutdown, eroding cash reserves.",
                provenance_type="CALCULATED",
                evidence_ids=[cash_node.id] if cash_node else [],
            )
        )
        hop_idx += 1

        # Hop 7: Debt Covenant Risk
        cov_node = self.graph_engine.get_node("FIN-DEBT-COVENANT")
        hops.append(
            PropagationHop(
                hop_order=hop_idx,
                domain="COVENANT",
                entity_id=cov_node.id if cov_node else "FIN-DEBT-COVENANT",
                entity_name=cov_node.name if cov_node else "Syndicated Debt Covenant (Quick Ratio >= 1.0)",
                metric_impact="Elevated credit distress & technical covenant compliance risk",
                quantitative_delta="Quick ratio compressed toward 1.0 limit",
                confidence=0.89,
                explanation="Cash depletion directly impairs liquidity covenants, creating risk of lending facility acceleration.",
                provenance_type="CALCULATED",
                evidence_ids=[cov_node.id] if cov_node else [],
            )
        )

        root_summary = (
            f"Cross-Domain Risk Propagation: A {disruption_days}-day outage at {supp_node.name} "
            f"depletes inventory buffer in {buffer_days:.0f} days, producing {downtime_days:.0f} days "
            f"of production downtime, ${total_rev_loss:,.2f} in lost revenue, and cash pressure on credit covenants."
        )

        return CrossDomainPropagationResult(
            origin_supplier_id=supp_node.id,
            origin_supplier_name=supp_node.name,
            found=True,
            trigger_event=f"Facility disruption of {disruption_days} days",
            propagation_chain=hops,
            total_financial_exposure_usd=total_rev_loss,
            impacted_products=impacted_product_names if products else [],
            impacted_components=[c.id for c in components],
            root_cause_summary=root_summary,
            assumptions=assumptions,
            missing_inputs=missing_inputs,
        )

    def trace_multi_supplier_disruption(
        self,
        supplier_ids: List[str],
        disruption_days: int = 45,
    ) -> List[CrossDomainPropagationResult]:
        """Trace disruptions across multiple suppliers simultaneously."""
        return [
            self.trace_disruption(supplier_id=sid, disruption_days=disruption_days)
            for sid in supplier_ids
        ]
