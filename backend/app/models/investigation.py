import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def get_utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Company(Base):
    __tablename__ = "companies"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name = Column(String(255), nullable=False)
    slug = Column(String(120), unique=True, index=True, nullable=False)
    is_demo = Column(Boolean, nullable=False, default=False)
    default_currency = Column(String(8), nullable=False, default="USD")
    cloud_ai_consent = Column(Boolean, nullable=False, default=False)
    cloud_ai_consent_by = Column(String(255), nullable=True)
    cloud_ai_consent_at = Column(DateTime(timezone=True), nullable=True)
    created_by = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class CompanyMembership(Base):
    __tablename__ = "company_memberships"
    __table_args__ = (UniqueConstraint("company_id", "user_id", name="uq_company_membership"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    role = Column(String(32), nullable=False, default="VIEWER")  # ADMIN, ANALYST, VIEWER
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class CompanySupplier(Base):
    __tablename__ = "company_suppliers"
    __table_args__ = (UniqueConstraint("company_id", "supplier_id", name="uq_company_supplier_id"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    supplier_id = Column(String(100), index=True, nullable=False)
    name = Column(String(255), nullable=False)
    country = Column(String(120), nullable=True)
    category = Column(String(120), nullable=True)
    tier = Column(Integer, nullable=True)
    lead_time_days = Column(Integer, nullable=True)
    single_source = Column(Boolean, nullable=True)
    financial_rating = Column(String(32), nullable=True)
    reliability_score = Column(Float, nullable=True)
    annual_spend = Column(Float, nullable=True)
    currency = Column(String(16), nullable=True)
    source_id = Column(String(36), ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), index=True, nullable=True)
    source_filename = Column(String(255), nullable=True)
    source_row = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class CompanyInventory(Base):
    __tablename__ = "company_inventory"
    __table_args__ = (UniqueConstraint("company_id", "part_id", name="uq_company_inventory_part_id"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    part_id = Column(String(100), index=True, nullable=False)
    part_name = Column(String(255), nullable=False)
    supplier_id = Column(String(100), nullable=True)
    current_stock_units = Column(Float, nullable=True)
    safety_stock_units = Column(Float, nullable=True)
    daily_consumption_units = Column(Float, nullable=True)
    reorder_lead_time_days = Column(Integer, nullable=True)
    unit_cost = Column(Float, nullable=True)
    finished_product = Column(String(255), nullable=True)
    daily_revenue_impact = Column(Float, nullable=True)
    currency = Column(String(16), nullable=True)
    unit_of_measure = Column(String(32), nullable=True)
    source_id = Column(String(36), ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), index=True, nullable=True)
    source_filename = Column(String(255), nullable=True)
    source_row = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class CompanyFinancial(Base):
    __tablename__ = "company_financials"
    __table_args__ = (UniqueConstraint("company_id", "period", name="uq_company_financial_period"),)

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    entity_name = Column(String(255), nullable=True)
    period = Column(String(64), index=True, nullable=False)
    period_start = Column(String(32), nullable=True)
    period_end = Column(String(32), nullable=True)
    days_in_period = Column(Integer, nullable=True)
    currency = Column(String(16), nullable=True)
    revenue = Column(Float, nullable=True)
    cogs = Column(Float, nullable=True)
    gross_profit = Column(Float, nullable=True)
    operating_expenses = Column(Float, nullable=True)
    operating_income = Column(Float, nullable=True)
    net_income = Column(Float, nullable=True)
    cash_and_equivalents = Column(Float, nullable=True)
    marketable_securities = Column(Float, nullable=True)
    accounts_receivable = Column(Float, nullable=True)
    inventory = Column(Float, nullable=True)
    current_assets = Column(Float, nullable=True)
    total_assets = Column(Float, nullable=True)
    accounts_payable = Column(Float, nullable=True)
    short_term_debt = Column(Float, nullable=True)
    current_liabilities = Column(Float, nullable=True)
    long_term_debt = Column(Float, nullable=True)
    total_debt = Column(Float, nullable=True)
    total_liabilities = Column(Float, nullable=True)
    total_equity = Column(Float, nullable=True)
    retained_earnings = Column(Float, nullable=True)
    operating_cash_flow = Column(Float, nullable=True)
    market_value_equity = Column(Float, nullable=True)
    source_id = Column(String(36), ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), index=True, nullable=True)
    source_filename = Column(String(255), nullable=True)
    source_row = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class CompanySupplyLink(Base):
    __tablename__ = "company_supply_links"
    __table_args__ = (
        UniqueConstraint("company_id", "supplier_id", "part_id", "product_name", name="uq_company_supply_link"),
    )

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    supplier_id = Column(String(100), index=True, nullable=False)
    part_id = Column(String(100), index=True, nullable=False)
    product_name = Column(String(255), nullable=False)
    daily_revenue_impact = Column(Float, nullable=True)
    allocation_pct = Column(Float, nullable=True)
    lead_time_days = Column(Integer, nullable=True)
    currency = Column(String(16), nullable=True)
    source_id = Column(String(36), ForeignKey("uploaded_data_sources.id", ondelete="SET NULL"), index=True, nullable=True)
    source_filename = Column(String(255), nullable=True)
    source_row = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class PdfExtractedSuggestion(Base):
    __tablename__ = "pdf_extracted_suggestions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    source_id = Column(String(36), ForeignKey("uploaded_data_sources.id", ondelete="CASCADE"), index=True, nullable=False)
    filename = Column(String(255), nullable=False)
    page_ref = Column(String(64), nullable=False)
    target_dataset = Column(String(32), nullable=False)  # financials | suppliers | inventory
    field_name = Column(String(64), nullable=False)
    suggested_value = Column(Text, nullable=False)
    excerpt = Column(Text, nullable=True)
    currency = Column(String(16), nullable=True)
    period = Column(String(64), nullable=True)
    status = Column(String(20), nullable=False, default="pending")  # pending | confirmed | rejected
    reviewed_by = Column(String(255), nullable=True)
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class Investigation(Base):
    __tablename__ = "investigations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), index=True, nullable=True)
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
    page_or_row = Column(String(255), nullable=True)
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


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    role = Column(String(32), nullable=False, default="VIEWER")  # ADMIN, ANALYST, VIEWER
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    jti = Column(String(64), primary_key=True)
    token_type = Column(String(20), nullable=False)  # access | refresh
    revoked_at = Column(DateTime(timezone=True), default=get_utc_now)
    expires_at = Column(DateTime(timezone=True), index=True, nullable=False)


class DocumentRecord(Base):
    __tablename__ = "documents"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), index=True, nullable=True)
    original_filename = Column(String(255), nullable=False)
    safe_storage_name = Column(String(255), nullable=False)
    file_type = Column(String(20), nullable=False)
    file_size_bytes = Column(Integer, nullable=False)
    content_hash = Column(String(64), index=True, nullable=False)
    total_chunks = Column(Integer, nullable=False, default=0)
    total_pages_or_rows = Column(Integer, nullable=True)
    status = Column(String(32), nullable=False, default="PROCESSED")
    entity_association = Column(String(255), nullable=True)
    document_class = Column(String(64), nullable=False)
    uploaded_by = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class BackgroundJob(Base):
    __tablename__ = "background_jobs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    job_type = Column(String(64), index=True, nullable=False)  # INVESTIGATION, EVALUATION, CONNECTOR_SYNC
    target_id = Column(String(64), index=True, nullable=True)
    idempotency_key = Column(String(128), index=True, nullable=True)
    status = Column(String(32), index=True, nullable=False, default="QUEUED")  # QUEUED, RUNNING, COMPLETED, FAILED, CANCELLED
    retry_count = Column(Integer, nullable=False, default=0)
    max_retries = Column(Integer, nullable=False, default=2)
    error_message = Column(Text, nullable=True)
    result_summary = Column(JSON, nullable=True)
    created_by = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class RuntimeSetting(Base):
    __tablename__ = "runtime_settings"

    key = Column(String(64), primary_key=True)
    value = Column(JSON, nullable=False)
    updated_by = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=get_utc_now, onupdate=get_utc_now)


class UploadedDataSource(Base):
    __tablename__ = "uploaded_data_sources"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), index=True, nullable=True)
    dataset_type = Column(String(32), nullable=True)  # suppliers | inventory | financials | links | pdf | generic
    filename = Column(String(255), nullable=False)
    file_type = Column(String(16), nullable=False)  # csv | xlsx | json | pdf
    sha256_hash = Column(String(64), index=True, nullable=False)
    size_bytes = Column(Integer, nullable=False, default=0)
    row_or_page_count = Column(Integer, nullable=False, default=0)
    status = Column(String(32), nullable=False, default="ingested")  # preview | ingested | failed
    entity_mapping = Column(JSON, nullable=True)
    validation_summary = Column(JSON, nullable=True)
    uploaded_by = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)

    records = relationship(
        "UploadedDataRecord",
        back_populates="source",
        cascade="all, delete-orphan",
    )


class UploadedDataRecord(Base):
    __tablename__ = "uploaded_data_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    source_id = Column(
        String(36),
        ForeignKey("uploaded_data_sources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    page_or_row = Column(String(255), index=True, nullable=False)
    record_index = Column(Integer, nullable=False, default=0)
    payload_json = Column(JSON, nullable=True)
    text_chunk = Column(Text, nullable=True)
    vector_chunk_id = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)

    source = relationship("UploadedDataSource", back_populates="records")


class SynthesisRun(Base):
    __tablename__ = "synthesis_runs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), index=True, nullable=True)
    title = Column(String(255), nullable=False)
    prompt = Column(Text, nullable=False)
    output_text = Column(Text, nullable=False, default="")
    citations_json = Column(JSON, nullable=True)
    llm_mode = Column(String(32), nullable=False, default="demo")
    provider = Column(String(64), nullable=False, default="demo-deterministic")
    model = Column(String(128), nullable=False, default="deterministic-rule-engine-v1")
    latency_ms = Column(Float, nullable=True)
    token_count = Column(Integer, nullable=True)
    status = Column(String(32), nullable=False, default="completed")  # completed | stopped | error
    created_by = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)

    feedback_items = relationship(
        "SynthesisFeedback",
        back_populates="run",
        cascade="all, delete-orphan",
    )


class SynthesisFeedback(Base):
    __tablename__ = "synthesis_feedback"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    run_id = Column(
        String(36),
        ForeignKey("synthesis_runs.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    evidence_id = Column(String(255), index=True, nullable=True)
    rating = Column(String(16), nullable=False)  # up | down
    reason_tag = Column(String(64), nullable=True)
    comment = Column(Text, nullable=True)
    created_by = Column(String(255), index=True, nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)

    run = relationship("SynthesisRun", back_populates="feedback_items")


class ScenarioSnapshot(Base):
    __tablename__ = "scenario_snapshots"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), index=True, nullable=True)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    parameters_json = Column(JSON, nullable=False)
    metrics_json = Column(JSON, nullable=False)
    narrative_report = Column(Text, nullable=True)
    created_by = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=get_utc_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    company_id = Column(String(36), index=True, nullable=True)
    timestamp = Column(DateTime(timezone=True), index=True, default=get_utc_now, nullable=False)
    actor_id = Column(String(36), index=True, nullable=True)
    actor_email = Column(String(255), index=True, nullable=True)
    actor_role = Column(String(32), nullable=True)
    action = Column(String(100), index=True, nullable=False)
    target_type = Column(String(64), nullable=True)
    target_id = Column(String(255), nullable=True)
    details_json = Column(JSON, nullable=True)
    status = Column(String(20), nullable=False, default="success")  # success | failed
