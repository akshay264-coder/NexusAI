import json
from pathlib import Path
from typing import List, Optional
from backend.app.evaluation.models import BenchmarkCase, BenchmarkDataset, BenchmarkDomain

DEFAULT_DATASET_PATH = Path(__file__).parent / "datasets" / "benchmark_cases.json"


class BenchmarkDatasetLoader:
    """Loads, validates, and filters controlled benchmark datasets."""

    def __init__(self, dataset_path: Path = DEFAULT_DATASET_PATH):
        self.dataset_path = Path(dataset_path)

    def load_dataset(self) -> BenchmarkDataset:
        if not self.dataset_path.exists():
            raise FileNotFoundError(f"Benchmark dataset not found at {self.dataset_path}")
        raw = json.loads(self.dataset_path.read_text(encoding="utf-8"))
        return BenchmarkDataset.model_validate(raw)

    def list_datasets_metadata(self) -> List[dict]:
        ds = self.load_dataset()
        domain_counts = {}
        for c in ds.cases:
            domain_counts[c.domain.value] = domain_counts.get(c.domain.value, 0) + 1
        return [
            {
                "dataset_id": ds.dataset_id,
                "version": ds.version,
                "description": ds.description,
                "is_synthetic": ds.is_synthetic,
                "total_cases": len(ds.cases),
                "domain_breakdown": domain_counts,
            }
        ]

    def get_cases(
        self,
        case_ids: Optional[List[str]] = None,
        domains: Optional[List[BenchmarkDomain]] = None,
    ) -> List[BenchmarkCase]:
        ds = self.load_dataset()
        cases = ds.cases
        if case_ids:
            wanted = set(case_ids)
            cases = [c for c in cases if c.case_id in wanted]
        if domains:
            allowed = set(domains)
            cases = [c for c in cases if c.domain in allowed]
        return cases
