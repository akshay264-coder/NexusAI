import csv
import json
from pathlib import Path
from backend.app.main import root
from backend.app.api.v1.health import check_health, readiness_probe
from backend.app.core.config import settings
from backend.app.core.database import init_db, SessionLocal
from backend.app.models.investigation import Investigation, AgentTask, EvidenceItem


def test_settings_load():
    assert settings.PROJECT_NAME == "NexusAI"
    assert settings.NEXUS_DEMO_MODE is True
    assert settings.API_V1_STR == "/api/v1"


def test_database_initialization_and_models():
    init_db()
    with SessionLocal() as session:
        inv = Investigation(
            title="Test Investigation",
            description="Testing DB persistence",
            target_entity="Apex Global Technologies",
            status="CREATED",
            risk_level="MEDIUM",
            risk_score=45.5,
        )
        session.add(inv)
        session.commit()
        session.refresh(inv)

        assert inv.id is not None
        assert inv.title == "Test Investigation"

        task = AgentTask(
            investigation_id=inv.id,
            agent_name="financial_agent",
            task_description="Compute liquidity ratios",
            status="PENDING",
        )
        session.add(task)

        evidence = EvidenceItem(
            investigation_id=inv.id,
            source_type="FINANCIAL_STATEMENT",
            source_name="2024-Q4 10-Q",
            extracted_text="Operating cash flow reached $21.2M",
            verification_status="VERIFIED",
        )
        session.add(evidence)
        session.commit()
        session.refresh(task)
        session.refresh(evidence)

        assert task.id is not None
        assert evidence.id is not None
        assert evidence.verification_status == "VERIFIED"


def test_health_endpoints():
    # Test Root
    data = root()
    assert "Welcome to NexusAI API" in data["message"]
    assert data["version"] == settings.VERSION
    assert data["mode"] == "demo"

    # Test Health with Database
    with SessionLocal() as db:
        health_data = check_health(db)
        assert health_data.status == "ok"
        assert health_data.project == "NexusAI"
        assert health_data.demo_mode is True
        assert "database" in health_data.services
        assert health_data.services["database"].status == "healthy"
        assert health_data.services["knowledge_graph"].status == "healthy"
        assert health_data.services["llm_engine"].status == "healthy"

    # Test Ready
    ready_data = readiness_probe()
    assert ready_data["status"] == "ready"
    assert ready_data["project"] == "NexusAI"


def test_synthetic_datasets_integrity():
    datasets_dir = Path("datasets/synthetic")
    assert (datasets_dir / "suppliers.csv").exists()
    assert (datasets_dir / "financial_statements.csv").exists()
    assert (datasets_dir / "inventory_operations.csv").exists()
    assert (datasets_dir / "disruption_scenarios.json").exists()

    # Check suppliers CSV
    with open(datasets_dir / "suppliers.csv", mode="r", encoding="utf-8") as f:
        reader = list(csv.DictReader(f))
        assert len(reader) >= 6
        assert "Pacific Silicon Foundry" in [r["name"] for r in reader]

    # Check financial statements CSV
    with open(datasets_dir / "financial_statements.csv", mode="r", encoding="utf-8") as f:
        fin_reader = list(csv.DictReader(f))
        assert len(fin_reader) >= 5
        assert float(fin_reader[0]["revenue"]) > 0

    # Check disruption scenarios JSON
    with open(datasets_dir / "disruption_scenarios.json", mode="r", encoding="utf-8") as f:
        scenarios = json.load(f)
        assert "SCENARIO_TAIWAN_SEMICONDUCTOR_HALT" in scenarios
        assert scenarios["SCENARIO_TAIWAN_SEMICONDUCTOR_HALT"]["total_revenue_exposure_usd"] == 18750000
