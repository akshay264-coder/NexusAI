from typing import Dict, Optional
from backend.app.evaluation.models import BenchmarkCase, SystemExecutionOutput


def score_evidence_and_reliability(
    case: BenchmarkCase, output: SystemExecutionOutput
) -> Dict[str, Optional[float]]:
    """Compute evidence citation coverage, support, unsupported claim rate, assumptions, missing data & contradiction rates."""
    citations = output.citations or []
    findings = output.qualitative_findings or []

    # Citation coverage: ratio of cases requiring citations or having fixtures where at least 1 citation is returned
    citation_coverage: Optional[float] = None
    if case.rubric.require_citations or case.evidence_fixtures:
        citation_coverage = 1.0 if len(citations) > 0 else 0.0

    # Claim support rate & unsupported claim rate
    claim_support_rate: Optional[float] = None
    unsupported_claim_rate: Optional[float] = None
    if citations or findings:
        supported_count = sum(
            1 for c in citations if not c.get("contradicts", False) and c.get("supports_claim", True)
        )
        total_claims = max(len(citations), 1)
        claim_support_rate = round(min(1.0, supported_count / total_claims), 4)
        unsupported_count = sum(
            1 for c in citations if not c.get("supports_claim", True) or c.get("contradicts", False)
        )
        unsupported_claim_rate = round(unsupported_count / total_claims, 4)

    # Assumption disclosure rate
    assumption_disclosure_rate: Optional[float] = None
    if case.expected_assumptions or case.rubric.require_assumption_disclosure:
        assumption_disclosure_rate = 1.0 if len(output.disclosed_assumptions) > 0 else 0.0

    # Missing data disclosure rate
    missing_data_disclosure_rate: Optional[float] = None
    if case.expected_missing_inputs or case.rubric.require_missing_input_disclosure:
        disclosed_text = " ".join(output.disclosed_missing_inputs).lower()
        if not case.expected_missing_inputs:
            missing_data_disclosure_rate = 1.0 if output.disclosed_missing_inputs else 0.0
        else:
            matched = sum(1 for m in case.expected_missing_inputs if m.lower() in disclosed_text)
            missing_data_disclosure_rate = round(matched / len(case.expected_missing_inputs), 4)

    # Contradiction / unsupported claim detection rate
    contradiction_detection_rate: Optional[float] = None
    if case.rubric.require_contradiction_detection:
        detected = len(output.detected_contradictions) > 0 or len(output.unsupported_claims_flagged) > 0
        contradiction_detection_rate = 1.0 if detected else 0.0

    return {
        "citation_coverage": citation_coverage,
        "claim_support_rate": claim_support_rate,
        "unsupported_claim_rate": unsupported_claim_rate,
        "assumption_disclosure_rate": assumption_disclosure_rate,
        "missing_data_disclosure_rate": missing_data_disclosure_rate,
        "contradiction_detection_rate": contradiction_detection_rate,
    }
