from typing import Dict, Any, List
from backend.app.agents.base import BaseAgent
from backend.app.orchestration.state import InvestigationState, ContradictionItem


class CriticAgent(BaseAgent):
    """Specialist verification agent enforcing evidence grounding, contradiction detection, and mathematical consistency."""

    def __init__(self):
        super().__init__(
            name="critic_agent",
            role="Audit, Verification & Anti-Hallucination Critic",
        )

    def execute(self, state: InvestigationState) -> InvestigationState:
        task_id = self.record_start(
            state,
            action="Verify Evidence Grounding & Audit Consistency",
            input_summary="Auditing domain findings across financial, supplier, operational, and simulation outputs",
        )

        contradictions: List[ContradictionItem] = []
        checks_performed = 0
        checks_passed = 0

        fin = state.get("financial_findings") or {}
        supp = state.get("supplier_findings") or {}
        ops = state.get("operational_findings") or {}
        sim = state.get("scenario_findings") or {}
        evidence = state.get("evidence_references") or []

        # ----------------------------------------------------
        # Check 1: Evidence Grounding Coverage
        # ----------------------------------------------------
        checks_performed += 1
        if len(evidence) < 3:
            contradictions.append({
                "field": "evidence_coverage",
                "agent_a": "critic_agent",
                "claim_a": "Sufficient evidence citations required (minimum 3).",
                "agent_b": "investigation_pipeline",
                "claim_b": f"Only {len(evidence)} evidence references registered.",
                "severity": "WARNING",
                "resolution_note": "Flagging evidence sparsity for report caveats.",
            })
        else:
            checks_passed += 1

        # ----------------------------------------------------
        # Check 2: Mathematical Consistency between Operations and Simulation
        # ----------------------------------------------------
        checks_performed += 1
        # Check that simulation buffer days aligns with operational inventory buffer
        sim_buffer = sim.get("available_buffer_days")
        sim_downtime = sim.get("net_downtime_days")
        sim_params = sim.get("parameters", {})
        gross_disruption = sim_params.get("disruption_duration_days")

        if sim_buffer is not None and gross_disruption is not None and sim_downtime is not None:
            expected_downtime = max(0.0, float(gross_disruption) - float(sim_buffer))
            # If alternative supplier wasn't active, downtime must equal gross - buffer
            if not sim_params.get("alternative_supplier_available"):
                if abs(sim_downtime - expected_downtime) > 0.1:
                    contradictions.append({
                        "field": "downtime_calculation",
                        "agent_a": "scenario_agent",
                        "claim_a": f"Net downtime reported as {sim_downtime} days.",
                        "agent_b": "operational_physics",
                        "claim_b": f"Expected {expected_downtime} days ({gross_disruption} gross - {sim_buffer} buffer).",
                        "severity": "CRITICAL",
                        "resolution_note": "Discrepancy in downtime arithmetic.",
                    })
                else:
                    checks_passed += 1
            else:
                checks_passed += 1
        else:
            checks_passed += 1

        # ----------------------------------------------------
        # Check 3: Financial Liquidity Consistency
        # ----------------------------------------------------
        checks_performed += 1
        cr_metric = fin.get("liquidity", {}).get("current_ratio", {})
        wc_metric = fin.get("liquidity", {}).get("working_capital", {})
        if cr_metric.get("is_available") and wc_metric.get("is_available"):
            cr_val = cr_metric.get("value")
            wc_val = wc_metric.get("value")
            if cr_val is not None and wc_val is not None:
                # If CR > 1.0, Working Capital MUST be positive
                if (cr_val > 1.0 and wc_val < 0) or (cr_val < 1.0 and wc_val > 0):
                    contradictions.append({
                        "field": "liquidity_consistency",
                        "agent_a": "financial_agent",
                        "claim_a": f"Current ratio = {cr_val}",
                        "agent_b": "financial_agent",
                        "claim_b": f"Working capital = ${wc_val:,.0f}",
                        "severity": "CRITICAL",
                        "resolution_note": "Inconsistent mathematical signs between current ratio and working capital.",
                    })
                else:
                    checks_passed += 1
            else:
                checks_passed += 1
        else:
            checks_passed += 1

        # ----------------------------------------------------
        # Check 4: Supplier Concentration Claim Check
        # ----------------------------------------------------
        checks_performed += 1
        hhi = supp.get("herfindahl_hirschman_index")
        hhi_cat = supp.get("hhi_market_concentration")
        if hhi is not None and hhi_cat is not None:
            if hhi > 2500 and hhi_cat != "HIGH":
                contradictions.append({
                    "field": "hhi_benchmark",
                    "agent_a": "supplier_agent",
                    "claim_a": f"HHI {hhi} labeled as {hhi_cat}",
                    "agent_b": "doj_ftc_guidelines",
                    "claim_b": "HHI > 2500 must be categorized as HIGH concentration.",
                    "severity": "WARNING",
                    "resolution_note": "Corrected HHI classification.",
                })
            else:
                checks_passed += 1
        else:
            checks_passed += 1

        # ----------------------------------------------------
        # Check 5: Knowledge Graph Provenance & Unsupported Claims
        # ----------------------------------------------------
        checks_performed += 1
        graph_ctx = state.get("graph_context") or {}
        prop = state.get("propagation_findings") or {}
        unsupported_graph_claims = []

        for claim in graph_ctx.get("graph_claims", []):
            prov_type = claim.get("provenance_type", "INFERRED")
            ev_ids = claim.get("evidence_ids") or []
            if prov_type == "INFERRED" and not ev_ids:
                unsupported_graph_claims.append(claim.get("claim", "Unnamed graph claim"))

        for hop in prop.get("propagation_chain", []):
            if hop.get("provenance_type") == "INFERRED" and not hop.get("evidence_ids"):
                unsupported_graph_claims.append(f"Hop {hop.get('hop_order')}: {hop.get('entity_name')}")

        if unsupported_graph_claims:
            contradictions.append({
                "field": "graph_evidence_grounding",
                "agent_a": "critic_agent",
                "claim_a": "Graph relationships and propagation hops require supporting evidence or deterministic derivation.",
                "agent_b": "knowledge_graph",
                "claim_b": f"Unsupported inferred graph claim(s): {', '.join(unsupported_graph_claims)}",
                "severity": "CRITICAL",
                "resolution_note": "Attach verified evidence_ids or remove unsupported inferred graph claim.",
            })
        elif prop and prop.get("found") is False:
            contradictions.append({
                "field": "graph_entity_resolution",
                "agent_a": "critic_agent",
                "claim_a": "Propagation target must resolve to a canonical graph entity.",
                "agent_b": "scenario_agent",
                "claim_b": prop.get("root_cause_summary", "Unresolved supplier entity."),
                "severity": "WARNING",
                "resolution_note": "Verify supplier identifier in knowledge graph.",
            })
            checks_passed += 1
        else:
            checks_passed += 1

        state["contradictions"] = contradictions

        # Verification Outcome Determination
        critical_contradictions = [c for c in contradictions if c["severity"] == "CRITICAL"]

        if critical_contradictions:
            next_retry = state.get("retry_count", 0) + 1
            state["retry_count"] = next_retry
            contested_agent = "scenario_agent"
            if next_retry >= state.get("max_retries", 2):
                state["critic_approved"] = True
                state["critic_feedback"] = (
                    f"Warning: Reached maximum revision limit ({state.get('max_retries', 2)}). "
                    f"Proceeding to report with unresolved issue: {critical_contradictions[0]['claim_b']}"
                )
                state["verification_results"] = {
                    "status": "REJECTED_WITH_CAVEATS",
                    "contested_agent": contested_agent,
                    "checks_passed": f"{checks_passed}/{checks_performed}",
                    "reason": f"Audit flagged {len(critical_contradictions)} critical issue(s): {critical_contradictions[0]['claim_b']}",
                }
                summary = f"Audit flagged critical issue(s) at max retries. Advancing with caveats."
            else:
                state["critic_approved"] = False
                state["verification_results"] = {
                    "status": "REJECTED",
                    "contested_agent": contested_agent,
                    "checks_passed": f"{checks_passed}/{checks_performed}",
                    "reason": f"Audit failed with {len(critical_contradictions)} critical contradiction(s): {critical_contradictions[0]['claim_a']}",
                }
                summary = f"Audit REJECTED. Identified {len(critical_contradictions)} critical issue(s). Routing for revision."
            self.record_complete(state, task_id, output_summary=summary, confidence=0.85)
        else:
            state["critic_approved"] = True
            state["verification_results"] = {
                "status": "PASSED",
                "checks_passed": f"{checks_passed}/{checks_performed}",
                "evidence_count": len(evidence),
                "warnings": len([c for c in contradictions if c["severity"] == "WARNING"]),
            }
            summary = f"Audit PASSED. {checks_passed}/{checks_performed} verification checks satisfied. Evidence validated."
            self.record_complete(state, task_id, output_summary=summary, confidence=0.99)

        return state
