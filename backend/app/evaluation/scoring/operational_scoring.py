from typing import Optional, Tuple
from backend.app.evaluation.models import BenchmarkCase, SystemExecutionOutput
from backend.app.evaluation.scoring.numeric_scoring import (
    evaluate_classification_predictions,
    evaluate_numeric_predictions,
)


def score_operational_case(
    case: BenchmarkCase, output: SystemExecutionOutput
) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    acc, mae = evaluate_numeric_predictions(
        case.expected_numbers,
        output.predicted_numbers,
        case.rubric.numerical_tolerance_pct,
        case.rubric.numerical_tolerance_abs,
    )
    cls_acc = evaluate_classification_predictions(
        case.expected_classifications, output.predicted_classifications
    )
    return acc, mae, cls_acc
