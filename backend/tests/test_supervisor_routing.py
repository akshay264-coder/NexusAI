import pytest
from backend.app.agents.supervisor import SupervisorAgent
from backend.app.orchestration.state import InvestigationState


def _create_initial_state() -> InvestigationState:
    return {
        "investigation_id": "TEST-INV-001",
        "user_query": "Investigate Taiwan Semiconductor disruption impact on operating liquidity and debt covenants",
        "target_company": "Apex Global Technologies",
        "input_datasets": {},
        "scenario_parameters": {},
        "financial_findings": None,
        "supplier_findings": None,
        "operational_findings": None,
        "scenario_findings": None,
        "propagation_findings": None,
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
        "created_at": "2026-11-17T22:00:00Z",
        "updated_at": "2026-11-17T22:00:00Z",
    }


def test_supervisor_planning():
    supervisor = SupervisorAgent()
    state = _create_initial_state()

    planned_state = supervisor.plan_investigation(state)

    assert "financial_analysis" in planned_state["active_subtasks"]
    assert "supplier_analysis" in planned_state["active_subtasks"]
    assert "operational_analysis" in planned_state["active_subtasks"]
    assert "scenario_simulation" in planned_state["active_subtasks"]
    assert planned_state["investigation_status"] == "ANALYZING"
    assert len(planned_state["agent_execution_history"]) == 1
    assert planned_state["agent_execution_history"][0]["status"] == "COMPLETED"


def test_supervisor_routing_progression():
    supervisor = SupervisorAgent()
    state = _create_initial_state()
    supervisor.plan_investigation(state)

    # 1. Initially needs financial analysis
    assert supervisor.route_next_step(state) == "financial_agent"

    # Simulate financial analysis completed
    state["financial_findings"] = {"status": "ok"}
    state["completed_subtasks"].append("financial_analysis")

    # 2. Needs supplier analysis
    assert supervisor.route_next_step(state) == "supplier_agent"

    # Simulate supplier analysis completed
    state["supplier_findings"] = {"status": "ok"}
    state["completed_subtasks"].append("supplier_analysis")

    # 3. Needs operational analysis
    assert supervisor.route_next_step(state) == "operational_agent"

    # Simulate operational analysis completed
    state["operational_findings"] = {"status": "ok"}
    state["completed_subtasks"].append("operational_analysis")

    # 4. Needs scenario simulation
    assert supervisor.route_next_step(state) == "scenario_agent"

    # Simulate scenario simulation completed
    state["scenario_findings"] = {"status": "ok"}
    state["completed_subtasks"].append("scenario_simulation")

    # 5. Domain tasks done -> Route to Critic
    assert supervisor.route_next_step(state) == "critic_agent"


def test_supervisor_critic_rejection_and_bounded_retry():
    supervisor = SupervisorAgent()
    state = _create_initial_state()
    supervisor.plan_investigation(state)
    state["financial_findings"] = {"status": "ok"}
    state["supplier_findings"] = {"status": "ok"}
    state["operational_findings"] = {"status": "ok"}
    state["scenario_findings"] = {"status": "ok"}
    state["completed_subtasks"] = [
        "financial_analysis",
        "supplier_analysis",
        "operational_analysis",
        "scenario_simulation",
    ]

    # Simulate Critic REJECTION on Retry 0
    state["critic_approved"] = False
    state["verification_results"] = {
        "status": "REJECTED",
        "contested_agent": "scenario_agent",
        "reason": "Calculated revenue loss contradicted inventory buffer claim.",
    }

    # First retry: supervisor should route back to scenario_agent for revision
    next_step = supervisor.route_next_step(state)
    assert next_step == "scenario_agent"
    assert state["retry_count"] == 1
    assert state["investigation_status"] == "REVISING"

    # Second rejection
    next_step_2 = supervisor.route_next_step(state)
    assert next_step_2 == "scenario_agent"
    assert state["retry_count"] == 2

    # Third check: max retries reached (2 of 2) -> must force proceed to report_agent, NOT infinite loop!
    next_step_3 = supervisor.route_next_step(state)
    assert next_step_3 == "report_agent"
    assert state["critic_approved"] is True
    assert "maximum revision limit" in state["critic_feedback"]


def test_supervisor_completion():
    supervisor = SupervisorAgent()
    state = _create_initial_state()
    state["final_report"] = {"title": "Verified Executive Intelligence Brief"}

    next_step = supervisor.route_next_step(state)
    assert next_step == "completed"
    assert state["investigation_status"] == "COMPLETED"
