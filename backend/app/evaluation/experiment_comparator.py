from typing import Dict
from backend.app.evaluation.models import ExperimentRecord


def compare_two_experiments(exp_a: ExperimentRecord, exp_b: ExperimentRecord) -> Dict[str, object]:
    """Compare aggregate metrics between two persisted experiments across shared configurations."""
    shared_configs = sorted(set(exp_a.aggregate_metrics.keys()) & set(exp_b.aggregate_metrics.keys()))
    deltas: Dict[str, Dict[str, object]] = {}

    for cfg in shared_configs:
        ma = exp_a.aggregate_metrics[cfg]
        mb = exp_b.aggregate_metrics[cfg]

        def _diff(x, y):
            if x is None or y is None:
                return None
            return round(y - x, 4)

        deltas[cfg] = {
            "delta_overall_score": _diff(ma.overall_score, mb.overall_score),
            "delta_numerical_accuracy": _diff(ma.numerical_accuracy, mb.numerical_accuracy),
            "delta_graph_path_recall": _diff(ma.graph_path_recall, mb.graph_path_recall),
            "delta_contradiction_detection_rate": _diff(ma.contradiction_detection_rate, mb.contradiction_detection_rate),
            "delta_avg_latency_ms": round(mb.avg_latency_ms - ma.avg_latency_ms, 2),
        }

    return {
        "experiment_a": exp_a.experiment_id,
        "experiment_b": exp_b.experiment_id,
        "shared_configs": shared_configs,
        "config_deltas": deltas,
    }
