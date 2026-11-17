from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class InvestigationCreate(BaseModel):
    title: str = Field(..., json_schema_extra={"example": "Q3 Supply Chain & Liquidity Exposure Review"})
    description: Optional[str] = Field(None, json_schema_extra={"example": "Assessing impact of Taiwan Semiconductor disruption on consumer electronics margin."})
    target_entity: str = Field(..., json_schema_extra={"example": "Apex Global Technologies"})
    selected_suppliers: Optional[List[str]] = Field(default_factory=list)
    scenario_parameters: Optional[Dict[str, Any]] = Field(default_factory=dict)


class AgentTaskRead(BaseModel):
    id: str
    agent_name: str
    task_description: str
    status: str
    confidence_score: Optional[float]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    output_data: Optional[Dict[str, Any]]

    model_config = ConfigDict(from_attributes=True)


class EvidenceItemRead(BaseModel):
    id: str
    source_type: str
    source_name: str
    page_or_row: Optional[str]
    extracted_text: str
    entity_associated: Optional[str]
    verification_status: str
    confidence_score: float

    model_config = ConfigDict(from_attributes=True)


class RecommendationRead(BaseModel):
    id: str
    priority: str
    action_title: str
    action_details: str
    estimated_cost_usd: Optional[float]
    estimated_risk_reduction: Optional[float]
    status: str
    decision_notes: Optional[str]

    model_config = ConfigDict(from_attributes=True)


class InvestigationRead(BaseModel):
    id: str
    title: str
    description: Optional[str]
    target_entity: str
    status: str
    risk_level: Optional[str]
    risk_score: Optional[float]
    created_at: datetime
    updated_at: datetime
    tasks: List[AgentTaskRead] = []
    evidence_items: List[EvidenceItemRead] = []
    recommendations: List[RecommendationRead] = []

    model_config = ConfigDict(from_attributes=True)
