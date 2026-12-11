from typing import Dict, Any, List
from backend.app.agents.base import BaseAgent
from backend.app.graph.builder import get_graph_engine
from backend.app.orchestration.state import InvestigationState


class SupervisorAgent(BaseAgent):
    """LangGraph Supervisor Agent responsible for task decomposition, dynamic delegation,

    bounded retries, verification routing, and termination.
    """

    def __init__(self):
        super().__init__(
            name="supervisor_agent",
            role="Investigation Orchestrator & Task Delegator",
        )

    def plan_investigation(self, state: InvestigationState) -> InvestigationState:
        """Decompose the user's natural-language inquiry into concrete domain subtasks."""
        task_id = self.record_start(
            state,
            action="Plan Investigation & Decompose Subtasks",
            input_summary=f"Query: '{state['user_query']}' for entity '{state['target_company']}'",
        )

        query_lower = state["user_query"].lower()
        subtasks: List[str] = []

        # Analyze required agents
        # By default in NexusAI, financial, supplier, and operational are baseline triad
        subtasks.extend(["financial_analysis", "supplier_analysis", "operational_analysis"])

        # Check if scenario simulation or stress testing is requested or warranted
        if any(w in query_lower for w in ["scenario", "disruption", "what-if", "halt", "shortage", "stress", "failure", "risk", "shock"]):
            subtasks.append("scenario_simulation")

        state["active_subtasks"] = subtasks
        state["completed_subtasks"] = []
        state["investigation_status"] = "ANALYZING"
        state["current_phase"] = "SPECIALIST_ANALYSIS"
        state["next_agent"] = "financial_agent"

        # Initialize shared Knowledge Graph context when enabled
        flags = state.get("eval_flags") or {}
        if flags.get("use_graph", True):
            kg = get_graph_engine()
            stats = kg.get_statistics()
            existing_ctx = state.get("graph_context") or {}
            state["graph_context"] = {
                **existing_ctx,
                "graph_analysis_required": True,
                "statistics": stats.model_dump(),
                "supplier_dependencies": existing_ctx.get("supplier_dependencies", []),
                "operational_paths": existing_ctx.get("operational_paths", []),
                "financial_exposure_paths": existing_ctx.get("financial_exposure_paths", []),
                "graph_claims": existing_ctx.get("graph_claims", []),
            }
        else:
            state["graph_context"] = None

        self.record_complete(
            state,
            task_id,
            output_summary=f"Decomposed investigation into {len(subtasks)} subtasks: {', '.join(subtasks)}",
            confidence=0.99,
        )
        return state

    def route_next_step(self, state: InvestigationState) -> str:
        """Deterministic conditional router deciding the next node in the LangGraph DAG."""
        # 0. Check if already completed
        if state.get("final_report") is not None:
            state["investigation_status"] = "COMPLETED"
            return "completed"

        # 1. Check if we need domain analysis
        completed = set(state.get("completed_subtasks", []))

        if "financial_analysis" not in completed and state.get("financial_findings") is None:
            return "financial_agent"

        if "supplier_analysis" not in completed and state.get("supplier_findings") is None:
            return "supplier_agent"

        if "operational_analysis" not in completed and state.get("operational_findings") is None:
            return "operational_agent"

        # 2. Check if scenario simulation is needed (requires supplier & operational findings)
        if "scenario_simulation" in state.get("active_subtasks", []):
            if "scenario_simulation" not in completed and state.get("scenario_findings") is None:
                return "scenario_agent"

        # 3. All domain analyses complete -> Route to Critic for verification (unless disabled in ablation)
        flags = state.get("eval_flags") or {}
        if not flags.get("use_critic", True):
            if state.get("verification_results") is None:
                state["critic_approved"] = True
                state["critic_feedback"] = "Critic verification disabled by ablation configuration."
                state["verification_results"] = {
                    "status": "SKIPPED",
                    "checks_passed": "0/0",
                    "reason": "Critic disabled for controlled ablation.",
                }
        elif not state.get("critic_approved", False) and state.get("verification_results") is None:
            return "critic_agent"

        # 4. Handle Critic Rejection & Bounded Revision
        if not state.get("critic_approved", False):
            # Check if bounded retries remain
            if state["retry_count"] < state["max_retries"]:
                state["retry_count"] += 1
                state["investigation_status"] = "REVISING"
                # Contested domain revision
                contested = state.get("verification_results", {}).get("contested_agent")
                if contested in ["financial_agent", "supplier_agent", "operational_agent", "scenario_agent"]:
                    return contested
                return "scenario_agent"
            else:
                # Max retries exceeded: Force advance with explicit disclosure of unresolved issues
                state["critic_approved"] = True
                state["critic_feedback"] = (
                    f"Warning: Reached maximum revision limit ({state['max_retries']}). "
                    f"Proceeding to report with documented confidence caveats."
                )

        # 5. If verified (or max revisions reached), route to Report Agent
        if state.get("final_report") is None:
            return "report_agent"

        # 6. Complete
        state["investigation_status"] = "COMPLETED"
        return "completed"
