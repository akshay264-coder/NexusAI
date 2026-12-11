from typing import List, Optional
from backend.app.evaluation.models import CaseScoreBreakdown


def summarize_performance(results: List[CaseScoreBreakdown]) -> dict:
    """Compute latency, completion rate, error rate, and real token/cost totals (None if unavailable)."""
    total = len(results)
    if total == 0:
        return {
            "completion_rate": 0.0,
            "error_rate": 0.0,
            "avg_latency_ms": 0.0,
            "total_tokens": None,
            "total_cost_usd": None,
        }

    completed = sum(1 for r in results if r.status == "COMPLETED")
    failed = sum(1 for r in results if r.status == "FAILED")
    applicable = sum(1 for r in results if r.status != "NOT_APPLICABLE")

    completion_rate = round(completed / applicable, 4) if applicable > 0 else 0.0
    error_rate = round(failed / total, 4)
    avg_latency = round(sum(r.latency_ms for r in results) / total, 2)

    token_vals = [r.token_usage for r in results if r.token_usage is not None]
    cost_vals = [r.estimated_cost_usd for r in results if r.estimated_cost_usd is not None]

    return {
        "completion_rate": completion_rate,
        "error_rate": error_rate,
        "avg_latency_ms": avg_latency,
        "total_tokens": sum(token_vals) if token_vals else None,
        "total_cost_usd": round(sum(cost_vals), 6) if cost_vals else None,
    }
