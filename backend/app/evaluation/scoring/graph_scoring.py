from typing import Optional, Tuple
from backend.app.evaluation.models import BenchmarkCase, SystemExecutionOutput


def score_graph_case(
    case: BenchmarkCase, output: SystemExecutionOutput
) -> Tuple[Optional[float], Optional[float], Optional[float]]:
    """Compute (risk_path_precision, risk_path_recall, path_completeness) against expected risk path nodes."""
    expected = case.expected_risk_paths
    if not expected:
        return None, None, None

    predicted = output.predicted_risk_paths
    if not predicted:
        return 0.0, 0.0, 0.0

    exp_set = set(expected)
    pred_set = set(predicted)
    tp = len(exp_set & pred_set)

    precision = round(tp / len(pred_set), 4)
    recall = round(tp / len(exp_set), 4)
    # Path completeness: Longest Common Subsequence (LCS) ratio of expected hops appearing in order
    m, n = len(expected), len(predicted)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if expected[i - 1] == predicted[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])
    completeness = round(dp[m][n] / m, 4)
    return precision, recall, completeness
