import pytest
from backend.app.orchestration.state import InvestigationState
from backend.app.agents.financial_agent import FinancialAgent
from backend.app.agents.supplier_agent import SupplierAgent
from backend.app.agents.operational_agent import OperationalAgent
from backend.app.agents.scenario_agent import ScenarioAgent
from backend.app.agents.critic_agent import CriticAgent
from backend.app.agents.report_agent import ReportAgent
from backend.app.agents.workflow import investigation_workflow
from backend.app.schemas.investigation import InvestigationCreate
from backend.app.core.database import SessionLocal, init_db
from backend.app.api.v1.investigations import (
    create_investigation,
    run_investigation,
    get_investigation_status,
    get_agent_execution_logs,
    get_investigation_results,
)


def _build_test_state() -> InvestigationState:
    return {
        "investigation_id": "TEST-AGENT-INV-01",
        "user_query": "Simulate 45-day Pacific Silicon Foundry disruption and trace cross-domain impact on liquidity and covenant risk",
        "target_company": "Apex Global Technologies",
        "input_datasets": {},
        "scenario_parameters": {
            "scenario_name": "Pacific Silicon Facility Disruption",
            "scenario_type": "SUPPLIER_FAILURE",
            "affected_supplier_id": "SUP-001",
            "disruption_duration_days": 45,
        },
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


# ---------------------------------------------------------------------------
# 1. SPECIALIST AGENT EXECUTION TESTS
# ---------------------------------------------------------------------------

def test_financial_agent_execution():
    agent = FinancialAgent()
    state = _build_test_state()

    updated = agent.execute(state)
    assert updated["financial_findings"] is not None
    assert "current_ratio" in updated["financial_findings"]["liquidity"]
    assert len(updated["evidence_references"]) >= 2
    assert "financial_analysis" in updated["completed_subtasks"]
    assert len(updated["agent_execution_history"]) == 1
    assert updated["agent_execution_history"][0]["status"] == "COMPLETED"


def test_supplier_agent_execution():
    agent = SupplierAgent()
    state = _build_test_state()

    updated = agent.execute(state)
    assert updated["supplier_findings"] is not None
    assert updated["supplier_findings"]["herfindahl_hirschman_index"] > 0
    assert "supplier_analysis" in updated["completed_subtasks"]


def test_operational_agent_execution():
    agent = OperationalAgent()
    state = _build_test_state()

    updated = agent.execute(state)
    assert updated["operational_findings"] is not None
    assert updated["operational_findings"]["critical_bottleneck_part"] is not None
    assert "operational_analysis" in updated["completed_subtasks"]


def test_scenario_agent_execution():
    agent = ScenarioAgent()
    state = _build_test_state()
    # Provide prior financial and operational findings
    state = FinancialAgent().execute(state)
    state = OperationalAgent().execute(state)

    updated = agent.execute(state)
    assert updated["scenario_findings"] is not None
    assert updated["propagation_findings"] is not None
    assert updated["scenario_findings"]["net_downtime_days"] == 15.0
    assert updated["scenario_findings"]["stressed"]["revenue_loss_usd"] == 18_750_000.0


def test_critic_agent_execution():
    critic = CriticAgent()
    state = _build_test_state()
    state = FinancialAgent().execute(state)
    state = SupplierAgent().execute(state)
    state = OperationalAgent().execute(state)
    state = ScenarioAgent().execute(state)

    verified_state = critic.execute(state)
    assert verified_state["verification_results"] is not None
    assert verified_state["critic_approved"] is True
    assert verified_state["verification_results"]["status"] == "PASSED"


def test_report_agent_execution():
    reporter = ReportAgent()
    state = _build_test_state()
    state = FinancialAgent().execute(state)
    state = SupplierAgent().execute(state)
    state = OperationalAgent().execute(state)
    state = ScenarioAgent().execute(state)
    state = CriticAgent().execute(state)

    final_state = reporter.execute(state)
    assert final_state["final_report"] is not None
    assert "REP-" in final_state["final_report"]["report_id"]
    assert len(final_state["final_report"]["recommendations"]) >= 3
    assert len(final_state["final_report"]["evidence_citations"]) >= 3
    assert final_state["investigation_status"] == "COMPLETED"


# ---------------------------------------------------------------------------
# 2. END-TO-END LANGGRAPH WORKFLOW TEST
# ---------------------------------------------------------------------------

def test_full_langgraph_investigation_workflow():
    state = _build_test_state()
    result = investigation_workflow.run(state)

    # 1. State must reach completion
    assert result["investigation_status"] == "COMPLETED"
    assert result["critic_approved"] is True
    assert result["final_report"] is not None

    # 2. All specialist domain findings must be populated
    assert result["financial_findings"] is not None
    assert result["supplier_findings"] is not None
    assert result["operational_findings"] is not None
    assert result["scenario_findings"] is not None
    assert result["propagation_findings"] is not None

    # 3. Agent execution history must capture all 7 agent runs in sequence
    history = result["agent_execution_history"]
    assert len(history) >= 7
    agent_names = [h["agent_name"] for h in history]
    assert "supervisor_agent" in agent_names
    assert "financial_agent" in agent_names
    assert "supplier_agent" in agent_names
    assert "operational_agent" in agent_names
    assert "scenario_agent" in agent_names
    assert "critic_agent" in agent_names
    assert "report_agent" in agent_names

    # All execution logs must have completed status
    for log in history:
        assert log["status"] == "COMPLETED"


# ---------------------------------------------------------------------------
# 3. FASTAPI INVESTIGATION CONTROLLER ENDPOINT TESTS
# ---------------------------------------------------------------------------

def test_fastapi_investigation_endpoints():
    init_db()
    with SessionLocal() as db:
        # 1. Create Investigation
        payload = InvestigationCreate(
            title="Q4 Supply Chain Disruption Audit",
            description="Examine Taiwan Silicon supply disruption",
            target_entity="Apex Global Technologies",
            scenario_parameters={
                "disruption_duration_days": 45,
                "affected_supplier_id": "SUP-001",
            },
        )
        inv = create_investigation(payload, db=db)
        assert inv.id is not None
        assert inv.status == "CREATED"

        # 2. Run Investigation (triggers LangGraph orchestration and DB persistence)
        run_res = run_investigation(id=inv.id, background_tasks=None, db=db)
        assert run_res["status"] == "COMPLETED"

        # 3. Check Status
        status_res = get_investigation_status(id=inv.id, db=db)
        assert status_res["status"] == "COMPLETED"
        assert status_res["critic_approved"] is True

        # 4. Check Agent Tasks
        agents_res = get_agent_execution_logs(id=inv.id, db=db)
        assert len(agents_res["tasks"]) >= 7

        # 5. Check Results
        results_res = get_investigation_results(id=inv.id, db=db)
        assert results_res["final_report"] is not None
        assert results_res["scenario_findings"]["net_downtime_days"] == 15.0
