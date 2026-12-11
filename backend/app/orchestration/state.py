from typing import TypedDict, List, Dict, Any, Optional
from datetime import datetime


class AgentExecutionLog(TypedDict):
    task_id: str
    agent_name: str
    action: str
    status: str  # STARTED, COMPLETED, FAILED, RETRIED, REJECTED
    start_time: str
    end_time: Optional[str]
    input_summary: str
    output_summary: str
    confidence_score: float
    error_message: Optional[str]
    token_usage: Optional[int]
    provider: str
    model: str


class EvidenceItemRef(TypedDict):
    id: str
    source_type: str
    source_name: str
    page_or_row: Optional[str]
    extracted_text: str
    claim_supported: str
    verification_status: str  # VERIFIED, CONTESTED, REJECTED
    confidence_score: float


class ContradictionItem(TypedDict):
    field: str
    agent_a: str
    claim_a: str
    agent_b: str
    claim_b: str
    severity: str  # CRITICAL, WARNING
    resolution_note: Optional[str]


class InvestigationState(TypedDict):
    # Core identifiers & inputs
    investigation_id: str
    user_query: str
    target_company: str
    input_datasets: Dict[str, Any]
    scenario_parameters: Optional[Dict[str, Any]]

    # Agent Domain Findings (Structured from Phase 2 Engines)
    financial_findings: Optional[Dict[str, Any]]
    supplier_findings: Optional[Dict[str, Any]]
    operational_findings: Optional[Dict[str, Any]]
    scenario_findings: Optional[Dict[str, Any]]
    propagation_findings: Optional[Dict[str, Any]]
    graph_context: Optional[Dict[str, Any]]
    eval_flags: Optional[Dict[str, Any]]

    # Evidence & Audit Trail
    evidence_references: List[EvidenceItemRef]
    contradictions: List[ContradictionItem]

    # Verification State
    critic_approved: bool
    critic_feedback: Optional[str]
    verification_results: Optional[Dict[str, Any]]

    # Final Output
    final_report: Optional[Dict[str, Any]]

    # State Machine & Supervisor Metadata
    investigation_status: str  # CREATED, DELEGATING, ANALYZING, SIMULATING, VERIFYING, REVISING, REPORTING, COMPLETED, FAILED
    active_subtasks: List[str]
    completed_subtasks: List[str]
    current_phase: str
    next_agent: Optional[str]
    retry_count: int
    max_retries: int
    agent_execution_history: List[AgentExecutionLog]
    created_at: str
    updated_at: str
