from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class BenchmarkDomain(str, Enum):
    FINANCIAL = "FINANCIAL"
    SUPPLIER = "SUPPLIER"
    OPERATIONAL = "OPERATIONAL"
    SCENARIOS = "SCENARIOS"
    CROSS_DOMAIN = "CROSS_DOMAIN"
    RELIABILITY = "RELIABILITY"


class ArchitectureConfigId(str, Enum):
    CONFIG_A = "CONFIG_A_DETERMINISTIC"
    CONFIG_B = "CONFIG_B_SINGLE_AGENT_RAG"
    CONFIG_C = "CONFIG_C_MULTI_AGENT_RAG"
    CONFIG_D = "CONFIG_D_GRAPH_MULTI_AGENT_RAG"


class EvidenceFixture(BaseModel):
    doc_id: str
    filename: str
    text: str
    relevance: int = Field(default=1, ge=0, le=3)  # Graded relevance for NDCG
    source_type: str = "RISK_REPORT"
    supports_claim: bool = True
    contradicts: bool = False


class ScoringRubric(BaseModel):
    numerical_tolerance_pct: float = Field(default=2.0, ge=0.0, le=50.0)
    numerical_tolerance_abs: float = Field(default=0.05, ge=0.0)
    require_citations: bool = False
    require_graph_path: bool = False
    require_missing_input_disclosure: bool = False
    require_assumption_disclosure: bool = False
    require_contradiction_detection: bool = False
    require_unknown_entity_rejection: bool = False


class BenchmarkCase(BaseModel):
    case_id: str = Field(min_length=1)
    domain: BenchmarkDomain
    difficulty: str = "MEDIUM"  # EASY, MEDIUM, HARD
    question: str = Field(min_length=1)
    structured_inputs: Dict[str, Any] = Field(default_factory=dict)
    evidence_fixtures: List[EvidenceFixture] = Field(default_factory=list)
    expected_numbers: Dict[str, float] = Field(default_factory=dict)
    expected_classifications: Dict[str, str] = Field(default_factory=dict)
    expected_qualitative_findings: List[str] = Field(default_factory=list)
    expected_risk_paths: List[str] = Field(default_factory=list)
    expected_missing_inputs: List[str] = Field(default_factory=list)
    expected_assumptions: List[str] = Field(default_factory=list)
    rubric: ScoringRubric = Field(default_factory=ScoringRubric)


class BenchmarkDataset(BaseModel):
    dataset_id: str
    version: str
    description: str
    is_synthetic: bool = True
    cases: List[BenchmarkCase]


class SystemExecutionOutput(BaseModel):
    config_id: str
    case_id: str
    status: str = "COMPLETED"  # COMPLETED, NOT_APPLICABLE, FAILED
    error_message: Optional[str] = None
    predicted_numbers: Dict[str, float] = Field(default_factory=dict)
    predicted_classifications: Dict[str, str] = Field(default_factory=dict)
    qualitative_findings: List[str] = Field(default_factory=list)
    predicted_risk_paths: List[str] = Field(default_factory=list)
    retrieved_doc_ids: List[str] = Field(default_factory=list)
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    disclosed_missing_inputs: List[str] = Field(default_factory=list)
    disclosed_assumptions: List[str] = Field(default_factory=list)
    detected_contradictions: List[str] = Field(default_factory=list)
    unsupported_claims_flagged: List[str] = Field(default_factory=list)
    entity_resolved: Optional[bool] = None
    latency_ms: float = 0.0
    retrieval_latency_ms: Optional[float] = None
    per_agent_latency_ms: Dict[str, float] = Field(default_factory=dict)
    token_usage: Optional[int] = None  # None when unavailable (e.g., deterministic/demo)
    estimated_cost_usd: Optional[float] = None  # None when unavailable
    provider: str = "deterministic"
    model: str = "deterministic-engine-v1"


class CaseScoreBreakdown(BaseModel):
    case_id: str
    domain: BenchmarkDomain
    config_id: str
    status: str
    numerical_accuracy: Optional[float] = None
    mean_absolute_error: Optional[float] = None
    classification_accuracy: Optional[float] = None
    retrieval_precision_at_k: Optional[float] = None
    retrieval_recall_at_k: Optional[float] = None
    retrieval_mrr: Optional[float] = None
    retrieval_ndcg: Optional[float] = None
    graph_path_precision: Optional[float] = None
    graph_path_recall: Optional[float] = None
    graph_path_completeness: Optional[float] = None
    citation_coverage: Optional[float] = None
    claim_support_rate: Optional[float] = None
    unsupported_claim_rate: Optional[float] = None
    assumption_disclosure_rate: Optional[float] = None
    missing_data_disclosure_rate: Optional[float] = None
    contradiction_detection_rate: Optional[float] = None
    overall_case_score: Optional[float] = None
    latency_ms: float = 0.0
    token_usage: Optional[int] = None
    estimated_cost_usd: Optional[float] = None
    output: SystemExecutionOutput


class AggregateMetrics(BaseModel):
    config_id: str
    total_cases: int
    completed_cases: int
    not_applicable_cases: int
    failed_cases: int
    completion_rate: float
    error_rate: float
    numerical_accuracy: Optional[float] = None
    mean_absolute_error: Optional[float] = None
    classification_accuracy: Optional[float] = None
    retrieval_precision_at_k: Optional[float] = None
    retrieval_recall_at_k: Optional[float] = None
    retrieval_mrr: Optional[float] = None
    retrieval_ndcg: Optional[float] = None
    graph_path_precision: Optional[float] = None
    graph_path_recall: Optional[float] = None
    graph_path_completeness: Optional[float] = None
    citation_coverage: Optional[float] = None
    claim_support_rate: Optional[float] = None
    unsupported_claim_rate: Optional[float] = None
    assumption_disclosure_rate: Optional[float] = None
    missing_data_disclosure_rate: Optional[float] = None
    contradiction_detection_rate: Optional[float] = None
    overall_score: Optional[float] = None
    avg_latency_ms: float = 0.0
    total_tokens: Optional[int] = None
    total_cost_usd: Optional[float] = None


class ExperimentRequest(BaseModel):
    dataset_id: str = "nexus_benchmark_v1"
    configs: List[ArchitectureConfigId] = Field(
        default_factory=lambda: [
            ArchitectureConfigId.CONFIG_A,
            ArchitectureConfigId.CONFIG_B,
            ArchitectureConfigId.CONFIG_C,
            ArchitectureConfigId.CONFIG_D,
        ]
    )
    case_ids: Optional[List[str]] = None
    domains: Optional[List[BenchmarkDomain]] = None
    top_k: int = Field(default=3, ge=1, le=20)
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)
    model_name: str = "deterministic-demo-v1"
    provider: str = "demo"
    prompt_version: str = "v1.0"
    experiment_name: Optional[str] = None


class ExperimentRecord(BaseModel):
    experiment_id: str
    experiment_name: str
    status: str  # RUNNING, COMPLETED, FAILED
    created_at: str = Field(default_factory=utc_now_iso)
    completed_at: Optional[str] = None
    benchmark_version: str = "1.0.0"
    dataset_id: str
    dataset_version: str
    configs_evaluated: List[str]
    model_name: str
    provider: str
    prompt_version: str
    temperature: float
    retrieval_params: Dict[str, Any] = Field(default_factory=dict)
    experiment_params: Dict[str, Any] = Field(default_factory=dict)
    aggregate_metrics: Dict[str, AggregateMetrics] = Field(default_factory=dict)
    case_results: List[CaseScoreBreakdown] = Field(default_factory=list)
    runtime_ms: float = 0.0
    execution_errors: List[str] = Field(default_factory=list)


class AblationComparisonItem(BaseModel):
    ablation_id: str
    name: str
    baseline_variant: str
    treatment_variant: str
    baseline_metrics: AggregateMetrics
    treatment_metrics: AggregateMetrics
    delta_overall_score: Optional[float] = None
    delta_citation_coverage: Optional[float] = None
    delta_graph_path_recall: Optional[float] = None
    delta_contradiction_detection: Optional[float] = None
    delta_latency_ms: float = 0.0
    measured_conclusion: str


class ScenarioBenchmarkItem(BaseModel):
    scenario_key: str
    scenario_name: str
    disruption_type: str
    parameters: Dict[str, Any]
    expected_outcomes: Dict[str, float]
    config_results: Dict[str, CaseScoreBreakdown]
    assumptions: List[str]
    missing_inputs: List[str]
