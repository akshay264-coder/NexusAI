from typing import Dict, Optional, Tuple


def evaluate_numeric_predictions(
    expected: Dict[str, float],
    predicted: Dict[str, float],
    tolerance_pct: float = 2.0,
    tolerance_abs: float = 0.05,
) -> Tuple[Optional[float], Optional[float]]:
    """Compute numerical agreement rate [0, 1] within tolerance and Mean Absolute Error."""
    if not expected:
        return None, None

    matches = 0
    abs_errors = []
    for key, exp_val in expected.items():
        pred_val = predicted.get(key)
        if pred_val is None:
            abs_errors.append(abs(exp_val))
            continue
        err = abs(float(pred_val) - float(exp_val))
        abs_errors.append(err)
        allowed = max(tolerance_abs, abs(float(exp_val)) * (tolerance_pct / 100.0))
        if err <= allowed:
            matches += 1

    accuracy = round(matches / len(expected), 4)
    mae = round(sum(abs_errors) / len(expected), 4)
    return accuracy, mae


def evaluate_classification_predictions(
    expected: Dict[str, str],
    predicted: Dict[str, str],
) -> Optional[float]:
    """Compute exact/substring classification agreement rate [0, 1]."""
    if not expected:
        return None
    matches = 0
    for key, exp_cls in expected.items():
        pred_cls = predicted.get(key)
        if pred_cls is not None and (
            pred_cls.strip().lower() == exp_cls.strip().lower()
            or exp_cls.strip().lower() in pred_cls.strip().lower()
        ):
            matches += 1
    return round(matches / len(expected), 4)
