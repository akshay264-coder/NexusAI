import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, DateTime, Float, ForeignKey, JSON
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    title = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    target_entity = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False, default="CREATED")  # CREATED, RUNNING, COMPLETED, FAILED
    risk_level = Column(String(20), nullable=True)  # LOW, MEDIUM, HIGH, CRITICAL
    risk_score = Column(Float, nullable=True, default=0.0)  # 0 to 100
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

    tasks = relationship("AgentTask", back_populates="investigation", cascade="all, delete-orphan")
    evidence_items = relationship("EvidenceItem", back_populates="investigation", cascade="all, delete-orphan")
    simulation_runs = relationship("SimulationRun", back_populates="investigation", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="investigation", cascade="all, delete-orphan")


class AgentTask(Base):
    __tablename__ = "agent_tasks"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    investigation_id = Column(String(36), ForeignKey("investigations.id"), nullable=False)
    agent_name = Column(String(100), nullable=False)
    task_description = Column(Text, nullable=False)
    status = Column(String(50), nullable=False, default="PENDING")  # PENDING, RUNNING, COMPLETED, REJECTED
    input_data = Column(JSON, nullable=True)
    output_data = Column(JSON, nullable=True)
    confidence_score = Column(Float, nullable=True, default=1.0)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    investigation = relationship("Investigation", back_populates="tasks")


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    investigation_id = Column(String(36), ForeignKey("investigations.id"), nullable=False)
    source_type = Column(String(100), nullable=False)  # FINANCIAL_STATEMENT, SUPPLIER_CONTRACT, ERP_CSV, TRADE_DATA
    source_name = Column(String(255), nullable=False)
    page_or_row = Column(String(50), nullable=True)
    extracted_text = Column(Text, nullable=False)
    entity_associated = Column(String(255), nullable=True)
    verification_status = Column(String(50), default="VERIFIED")  # VERIFIED, CONTESTED, REJECTED
    confidence_score = Column(Float, default=1.0)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)

    investigation = relationship("Investigation", back_populates="evidence_items")


class SimulationRun(Base):
    __tablename__ = "simulation_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    investigation_id = Column(String(36), ForeignKey("investigations.id"), nullable=False)
    scenario_type = Column(String(100), nullable=False)  # SUPPLIER_FAILURE, LOGISTICS_DISRUPTION, PRICE_SURGE
    parameters = Column(JSON, nullable=False)
    baseline_metrics = Column(JSON, nullable=False)
    shocked_metrics = Column(JSON, nullable=False)
    delta_metrics = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)

    investigation = relationship("Investigation", back_populates="simulation_runs")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    investigation_id = Column(String(36), ForeignKey("investigations.id"), nullable=False)
    priority = Column(String(20), nullable=False)  # HIGH, MEDIUM, LOW
    action_title = Column(String(255), nullable=False)
    action_details = Column(Text, nullable=False)
    estimated_cost_usd = Column(Float, nullable=True)
    estimated_risk_reduction = Column(Float, nullable=True)
    status = Column(String(50), default="PENDING_APPROVAL")  # PENDING_APPROVAL, APPROVED, REJECTED
    approved_by = Column(String(100), nullable=True)
    decision_notes = Column(Text, nullable=True)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)

    investigation = relationship("Investigation", back_populates="recommendations")


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    experiment_name = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False, default="RUNNING")  # RUNNING, COMPLETED, FAILED
    benchmark_version = Column(String(50), nullable=False, default="1.0.0")
    dataset_id = Column(String(100), nullable=False)
    dataset_version = Column(String(50), nullable=False)
    configs_evaluated = Column(JSON, nullable=False)
    model_name = Column(String(100), nullable=False)
    provider = Column(String(100), nullable=False)
    prompt_version = Column(String(50), nullable=False, default="v1.0")
    temperature = Column(Float, nullable=False, default=0.0)
    retrieval_params = Column(JSON, nullable=True)
    experiment_params = Column(JSON, nullable=True)
    aggregate_metrics = Column(JSON, nullable=True)
    runtime_ms = Column(Float, nullable=True, default=0.0)
    execution_errors = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    case_results = relationship("ExperimentCaseResult", back_populates="experiment", cascade="all, delete-orphan")


class ExperimentCaseResult(Base):
    __tablename__ = "experiment_case_results"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    experiment_id = Column(String(36), ForeignKey("experiment_runs.id"), nullable=False)
    case_id = Column(String(100), nullable=False)
    domain = Column(String(50), nullable=False)
    config_id = Column(String(100), nullable=False)
    status = Column(String(50), nullable=False)
    overall_case_score = Column(Float, nullable=True)
    latency_ms = Column(Float, nullable=False, default=0.0)
    score_payload = Column(JSON, nullable=False)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)

    experiment = relationship("ExperimentRun", back_populates="case_results")
