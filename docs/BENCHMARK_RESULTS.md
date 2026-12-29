# NexusAI — Verified Evaluation Benchmark Results (`docs/BENCHMARK_RESULTS.md`)

> **Execution Disclosure:** All numbers below were produced by an actual execution of `backend/app/evaluation/benchmark_runner.py` against `backend/app/evaluation/datasets/benchmark_cases.json` (`nexus_benchmark_v1`, v`1.0.0`, **33 synthetic enterprise cases**) on **2026-12-29** in **`demo` / deterministic mode** (`NEXUS_DEMO_MODE=true`, `LLM_MODE=demo`). No live external LLM API keys (`GEMINI_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`, `ANTHROPIC_API_KEY`) were configured in `.env`. Token usage and USD API cost are reported honestly as `N/A` in deterministic mode.

---

## 1. Architecture Comparison Summary (`top_k = 3`, Total Runtime `1,033.7 ms`)

| Configuration | Cases Completed | Pass / Completion Rate | Numerical Acc | Classif. Acc | Retrieval (P@3 / R@3 / MRR / NDCG) | Graph Recall | Citation Cov. | Claim Support | Contradiction Det. | Overall Score | Latency (Median / p95) | Tokens / Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Config A — Deterministic Baseline** | 25 / 33 (8 N/A) | 100.0% | 1.0000 | 1.0000 | 0.0000 / 0.0000 / 0.0000 / 0.0000 | N/A | 0.0000 | 0.0000 | N/A | **0.4800** | 0.12 ms / 2.03 ms | N/A |
| **Config B — Single-Agent RAG** | 33 / 33 | 100.0% | 0.0000 | 0.0000 | 1.0000 / 1.0000 / 1.0000 / 1.0000 | 0.0000 | 1.0000 | 0.5758 | 0.0000 | **0.3586** | 0.59 ms / 1.27 ms | N/A |
| **Config C — Multi-Agent RAG** | 33 / 33 | 100.0% | 0.8214 | 1.0000 | 1.0000 / 1.0000 / 1.0000 / 1.0000 | 0.0000 | 1.0000 | 0.9610 | 0.5000 | **0.8506** | 10.22 ms / 13.04 ms | N/A |
| **Config D — Graph + Multi-Agent RAG** | **33 / 33** | **100.0%** | **1.0000** | **1.0000** | **1.0000 / 1.0000 / 1.0000 / 1.0000** | **1.0000** | **1.0000** | **0.9610** | **1.0000** | **0.9668** | **19.71 ms / 25.98 ms** | **N/A** |

*Note: Zero failures (`failed_cases = 0`) across all 4 configurations (132 total case evaluations).*

---

## 2. All 7 Domain & Quality Scorers (`backend/app/evaluation/scoring/`)

| Scorer Module | Metric(s) Measured | Config A (Det.) | Config B (Single RAG) | Config C (Multi RAG) | Config D (Graph + Multi) |
|---|---|---:|---:|---:|---:|
| **`evidence_scoring.py`** | Citation Coverage / Claim Support / Unsupported Claim Rate / Assumption Disclosure / Missing Data Disclosure / Contradiction Detection | `0.0000` / `0.0000` / `0.0000` / `1.0000` / `1.0000` / `N/A` | `1.0000` / `0.5758` / `0.0303` / `0.0000` / `0.3333` / `0.0000` | `1.0000` / `0.9610` / `0.0087` / `1.0000` / `0.3333` / `0.5000` | `1.0000` / `0.9610` / `0.0087` / `1.0000` / `0.6667` / `1.0000` |
| **`numeric_scoring.py`** | Aggregate Numerical Accuracy (tolerance-checked) | `1.0000` | `0.0000` | `0.8214` | **`1.0000`** |
| **`financial_scoring.py`** | `FINANCIAL` (6 cases): Num Acc / Classif. Acc / Overall | `1.0000` / `1.0000` / `0.3889` | `0.0000` / `0.0000` / `0.6111` | `1.0000` / `1.0000` / `1.0000` | **`1.0000` / `1.0000` / `1.0000`** |
| **`supplier_scoring.py`** | `SUPPLIER` (5 cases): Num Acc / Classif. Acc / Overall | `1.0000` / `1.0000` / `0.4667` | `0.0000` / `0.0000` / `0.5333` | `1.0000` / `1.0000` / `1.0000` | **`1.0000` / `1.0000` / `1.0000`** |
| **`operational_scoring.py`** | `OPERATIONAL` (5 cases): Num Acc / Classif. Acc / Overall | `1.0000` / `1.0000` / `0.3666` | `0.0000` / `0.0000` / `0.6334` | `1.0000` / `1.0000` / `1.0000` | **`1.0000` / `1.0000` / `1.0000`** |
| **`graph_scoring.py`** | Path Precision / Path Recall / Path Completeness (`CROSS_DOMAIN`, 5 cases) | `N/A` / `N/A` / `N/A` | `0.0000` / `0.0000` / `0.0000` | `0.0000` / `0.0000` / `0.0000` | **`0.7429` / `1.0000` / `1.0000`** |
| **`scenario_scoring.py`** | `SCENARIOS` (7 cases): Num Acc / Overall | `1.0000` / `0.6429` | `0.0000` / `0.0714` | `1.0000` / `1.0000` | **`1.0000` / `1.0000`** |

### Additional Domain Slice (`RELIABILITY`, 5 cases)
- **Config A (2 applicable):** Overall `0.5000`
- **Config B (5 cases):** Overall `0.1667`
- **Config C (5 cases):** Overall `0.5810`
- **Config D (5 cases):** Overall **`0.7810`**

### Retrieval & Latency Details
- **Retrieval (`top_k = 3`):** All RAG-enabled configurations (`B`, `C`, `D`) achieved `Precision@3 = 1.0000`, `Recall@3 = 1.0000`, `MRR = 1.0000`, `NDCG = 1.0000` on the controlled fixture corpus.
- **Latency (in-process deterministic execution, NOT network-bound hosted LLMs):**
  - Config A: avg `0.27 ms` · median `0.12 ms` · p95 `2.03 ms`
  - Config B: avg `0.47 ms` · median `0.59 ms` · p95 `1.27 ms`
  - Config C: avg `10.04 ms` · median `10.22 ms` · p95 `13.04 ms`
  - Config D: avg `19.93 ms` · median `19.71 ms` · p95 `25.98 ms`

---

## 3. Exact CLI Command to Reproduce

```powershell
# Windows (PowerShell)
.\.venv\Scripts\python.exe -c "import os, tempfile, statistics, json; from pathlib import Path; tmp_db = Path(tempfile.gettempdir()) / 'nexusai_bench_tmp.db'; tmp_db.exists() and tmp_db.unlink(); os.environ['DATABASE_URL'] = f'sqlite:///{tmp_db.as_posix()}'; os.environ['NEXUS_DEMO_MODE'] = 'true'; os.environ['LLM_MODE'] = 'demo'; from backend.app.core.database import SessionLocal, init_db; from backend.app.evaluation.benchmark_runner import run_benchmark_experiment; from backend.app.evaluation.models import ArchitectureConfigId, ExperimentRequest; init_db(); db = SessionLocal(); rec = run_benchmark_experiment(db, ExperimentRequest(experiment_name='Showcase Verified Benchmark', configs=list(ArchitectureConfigId), top_k=3)); print(json.dumps({k: v.model_dump() for k, v in rec.aggregate_metrics.items()}, indent=2)); db.close(); tmp_db.unlink(missing_ok=True)"
```

*(You can also run the same benchmark interactively from the **Evaluation** workspace or via `POST /api/v1/evaluation/run`.)*

---

## 4. Known Interpretation Limits
- Synthetic benchmark fixtures (`nexus_benchmark_v1`) measure architectural correctness, deterministic math preservation, graph traversal coverage, and citation/verification behavior — not open-ended real-world LLM reasoning quality.
- Live external LLM inference latency, token usage, and USD cost remain unmeasured (`N/A`) until live API keys or Ollama are connected.
- `missing_data_disclosure_rate` (`0.6667`) and `graph_path_precision` (`0.7429`) on Config D represent real areas for improvement rather than perfect scores.
