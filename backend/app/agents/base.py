import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from backend.app.core.llm_provider import LLMProvider
from backend.app.orchestration.state import InvestigationState, AgentExecutionLog


def get_utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


class BaseAgent:
    """Base class for all NexusAI agents providing structured execution tracing and error handling."""

    def __init__(self, name: str, role: str):
        self.name = name
        self.role = role
        self.llm = LLMProvider()

    def record_start(self, state: InvestigationState, action: str, input_summary: str) -> str:
        task_id = str(uuid.uuid4())
        log_entry: AgentExecutionLog = {
            "task_id": task_id,
            "agent_name": self.name,
            "action": action,
            "status": "STARTED",
            "start_time": get_utc_timestamp(),
            "end_time": None,
            "input_summary": input_summary,
            "output_summary": "Executing task...",
            "confidence_score": 1.0,
            "error_message": None,
            "token_usage": 0,
            "provider": self.llm.provider,
            "model": self.llm.model,
        }
        state["agent_execution_history"].append(log_entry)
        state["updated_at"] = get_utc_timestamp()
        return task_id

    def record_complete(
        self,
        state: InvestigationState,
        task_id: str,
        output_summary: str,
        confidence: float = 1.0,
        tokens: int = 0,
    ) -> None:
        for entry in state["agent_execution_history"]:
            if entry["task_id"] == task_id:
                entry["status"] = "COMPLETED"
                entry["end_time"] = get_utc_timestamp()
                entry["output_summary"] = output_summary
                entry["confidence_score"] = confidence
                entry["token_usage"] = tokens
                break
        state["updated_at"] = get_utc_timestamp()

    def record_failure(
        self,
        state: InvestigationState,
        task_id: str,
        error_msg: str,
    ) -> None:
        for entry in state["agent_execution_history"]:
            if entry["task_id"] == task_id:
                entry["status"] = "FAILED"
                entry["end_time"] = get_utc_timestamp()
                entry["output_summary"] = "Task failed."
                entry["error_message"] = error_msg
                break
        state["updated_at"] = get_utc_timestamp()
