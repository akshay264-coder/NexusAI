from langgraph.graph import StateGraph, START, END
from backend.app.orchestration.state import InvestigationState
from backend.app.agents.supervisor import SupervisorAgent
from backend.app.agents.financial_agent import FinancialAgent
from backend.app.agents.supplier_agent import SupplierAgent
from backend.app.agents.operational_agent import OperationalAgent
from backend.app.agents.scenario_agent import ScenarioAgent
from backend.app.agents.critic_agent import CriticAgent
from backend.app.agents.report_agent import ReportAgent


class InvestigationWorkflow:
    """Compiles and executes the LangGraph multi-agent risk intelligence workflow."""

    def __init__(self):
        self.supervisor = SupervisorAgent()
        self.financial_agent = FinancialAgent()
        self.supplier_agent = SupplierAgent()
        self.operational_agent = OperationalAgent()
        self.scenario_agent = ScenarioAgent()
        self.critic_agent = CriticAgent()
        self.report_agent = ReportAgent()

        self.compiled_app = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(InvestigationState)

        # 1. Register Nodes
        graph.add_node("supervisor", self.supervisor.plan_investigation)
        graph.add_node("financial_agent", self.financial_agent.execute)
        graph.add_node("supplier_agent", self.supplier_agent.execute)
        graph.add_node("operational_agent", self.operational_agent.execute)
        graph.add_node("scenario_agent", self.scenario_agent.execute)
        graph.add_node("critic_agent", self.critic_agent.execute)
        graph.add_node("report_agent", self.report_agent.execute)

        # 2. Wire Entry Point
        graph.add_edge(START, "supervisor")

        # Routing map
        routing_map = {
            "financial_agent": "financial_agent",
            "supplier_agent": "supplier_agent",
            "operational_agent": "operational_agent",
            "scenario_agent": "scenario_agent",
            "critic_agent": "critic_agent",
            "report_agent": "report_agent",
            "completed": END,
        }

        # 3. Dynamic Conditional Edges from Supervisor
        graph.add_conditional_edges("supervisor", self.supervisor.route_next_step, routing_map)

        # 4. Return to Router after each specialist execution
        for specialist in [
            "financial_agent",
            "supplier_agent",
            "operational_agent",
            "scenario_agent",
            "critic_agent",
        ]:
            graph.add_conditional_edges(specialist, self.supervisor.route_next_step, routing_map)

        # 5. Terminal edge from Report Agent
        graph.add_edge("report_agent", END)

        return graph.compile()

    def run(self, initial_state: InvestigationState) -> InvestigationState:
        """Run the multi-agent graph from initial state to completion."""
        return self.compiled_app.invoke(initial_state)


# Global singleton workflow instance
investigation_workflow = InvestigationWorkflow()
