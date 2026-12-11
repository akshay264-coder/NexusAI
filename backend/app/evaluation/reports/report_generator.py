from typing import List
from backend.app.evaluation.models import AblationComparisonItem, ExperimentRecord


def format_metrics_markdown_table(record: ExperimentRecord) -> str:
    """Format an executed ExperimentRecord's aggregate metrics as a Markdown comparison table."""
    lines = [
        "| Configuration | Completion | Numerical Acc | Retrieval R@3 | Path Recall | Citation Cov | Contradiction Det | Avg Latency (ms) | Overall |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for cfg, m in record.aggregate_metrics.items():
        def _fmt(v):
            return "N/A" if v is None else f"{v:.4f}"

        lines.append(
            f"| `{cfg}` | {m.completion_rate:.2f} | {_fmt(m.numerical_accuracy)} | {_fmt(m.retrieval_recall_at_k)} | "
            f"{_fmt(m.graph_path_recall)} | {_fmt(m.citation_coverage)} | {_fmt(m.contradiction_detection_rate)} | "
            f"{m.avg_latency_ms:.2f} | {_fmt(m.overall_score)} |"
        )
    return "\n".join(lines)


def format_ablation_markdown_table(ablations: List[AblationComparisonItem]) -> str:
    lines = [
        "| Ablation | Delta Overall | Delta Citation Cov | Delta Path Recall | Delta Contradiction | Delta Latency (ms) | Measured Conclusion |",
        "|---|---|---|---|---|---|---|",
    ]
    for ab in ablations:
        def _fmt(v):
            return "N/A" if v is None else f"{v:+.4f}"

        lines.append(
            f"| {ab.name} | {_fmt(ab.delta_overall_score)} | {_fmt(ab.delta_citation_coverage)} | "
            f"{_fmt(ab.delta_graph_path_recall)} | {_fmt(ab.delta_contradiction_detection)} | "
            f"{ab.delta_latency_ms:+.2f} | {ab.measured_conclusion} |"
        )
    return "\n".join(lines)
