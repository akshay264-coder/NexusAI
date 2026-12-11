# Evaluation & Benchmarking Methodology (`docs/evaluation_methodology.md`)

NexusAI includes a reproducible evaluation engine (`backend/app/evaluation/`) built to answer one primary research question: **does combining deterministic financial/operational engines with multi-agent LangGraph orchestration, evidence RAG, dynamic knowledge-graph context, and a Critic gate outperform simpler single-agent or uncoordinated alternatives?**

---

## 1. Benchmark Suite (`nexus_benchmark_v1`)

33 controlled synthetic test cases (`backend/app/evaluation/datasets/benchmark_cases.json`) span six categories:
- `FINANCIAL` (6 cases): Liquidity deterioration, profitability margins, leverage, DSO, DIO, CCC.
- `SUPPLIER` (5 cases): HHI concentration, multi-source vs. single-source exposure, supplier substitution.
- `OPERATIONAL` (5 cases): Bottleneck identification, Days of Supply, safety stock deficits, reorder points, lead-time gaps.
- `SCENARIOS` (7 cases): Supplier shutdown, freight surge, raw material price increase, demand spike/drop, alternative supplier, combined multi-shock.
- `CROSS_DOMAIN` (5 cases): Multi-hop supplier-to-financial covenant propagation.
- `RELIABILITY` (5 cases): Missing inputs, injected contradictory evidence, unknown suppliers, unsupported claims, out-of-scope prompts.

---

## 2. Four Architecture Configurations Evaluated

| ID | Configuration | Components Active |
|---|---|---|
| `CONFIG_A_DETERMINISTIC` | Deterministic Baseline | Phase 2 math calculators only (no LLM, no RAG, no Graph) |
| `CONFIG_B_SINGLE_AGENT_RAG` | Single-Agent RAG | Isolated `HybridRetriever` + single LLM/demo synthesis pass |
| `CONFIG_C_MULTI_AGENT_RAG` | Multi-Agent RAG | LangGraph Supervisor + 6 specialists + RAG + Critic (`use_graph=False`) |
| `CONFIG_D_GRAPH_MULTI_AGENT_RAG` | Graph-Enhanced Multi-Agent RAG | Full NexusAI LangGraph pipeline + RAG + Knowledge Graph + Critic (`use_graph=True`) |

Unsupported capabilities (e.g., cross-domain graph paths on Config A) are marked `NOT_APPLICABLE` rather than penalized or fabricated.

---

## 3. Metric Formula Definitions

- **Numerical Accuracy & MAE:** Prediction $y$ matches expected baseline $y^*$ when $|y - y^*| \le \max(\text{abs\_tol}, |y^*| \cdot \text{rel\_tol})$. Cases without expected numeric fields score `NOT_APPLICABLE`.
- **Retrieval (`P@K`, `R@K`, `MRR`, `NDCG@K`):** Computed over `top_k` returned document chunks against ground-truth relevant document IDs attached to each benchmark case.
- **Graph Path Recall & Completeness:** Longest Common Subsequence (LCS) ratio and node coverage of returned propagation paths vs. expected risk-chain targets (`SUP-* -> PART-* -> Product -> Financial`).
- **Evidence & Contradiction Reliability:** Measures `citation_coverage`, `claim_support_rate`, `unsupported_claim_rate`, `assumption_disclosure_rate`, `missing_data_disclosure_rate`, and `contradiction_detection_rate` without treating similarity scores as proof.

---

## 4. Measured Baseline Results (`NEXUS_DEMO_MODE=true`)

*(Source: [PHASE_7_EVALUATION_REPORT.md](../PHASE_7_EVALUATION_REPORT.md); executed in-process on local Windows Python 3.13 in deterministic Demo Mode without network latency. External OpenAI, Anthropic, and Ollama trials were **not executed** because live API credentials/services were unavailable locally, so external token counts and estimated costs are recorded as **`Unavailable / N/A`**.)*

| Configuration | Completion | Numerical Acc | Retrieval R@3 | Path Recall | Citation Cov | Contradiction Det | Avg Latency (ms) | Overall Score |
|---|---|---|---|---|---|---|---|---|
| `CONFIG_A_DETERMINISTIC` | 1.00 | 1.0000 | 0.0000 | N/A | 0.0000 | N/A | 1.04 | **0.4800** |
| `CONFIG_B_SINGLE_AGENT_RAG` | 1.00 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 0.68 | **0.3586** |
| `CONFIG_C_MULTI_AGENT_RAG` | 1.00 | 0.8214 | 1.0000 | 0.0000 | 1.0000 | 0.5000 | 11.37 | **0.8506** |
| `CONFIG_D_GRAPH_MULTI_AGENT_RAG` | 1.00 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 14.96 | **0.9668** |

- **Ablation Highlights:** Enabling Knowledge Graph context increased cross-domain path recall from `0.0000` to `1.0000` (`+0.1162` overall score, `+5.67 ms` latency). Enabling Critic verification raised contradiction detection from `0.0000` to `1.0000` (`+1.63 ms` latency).
- **Controlled Scenario Stress Benchmarks:** All 9 scenarios passed with `1.0000` numerical agreement under Configs A and D.
