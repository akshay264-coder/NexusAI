# NexusAI Repeatable Demonstration Guide

This guide allows any developer, evaluator, or interviewer to run and verify **NexusAI** locally in **Demo Mode** (`NEXUS_DEMO_MODE=true`) without paid external API keys, GPUs, Neo4j, or Qdrant.

> **Disclosure:** All preloaded enterprise financial statements, supplier directories, inventory records, and disruption scenarios represent **synthetic demonstration data** for *Apex Global Technologies*.

---

## 1. Synthetic Demonstration Assets (`datasets/synthetic/`)

| File | Contents | Purpose in Workflow |
|---|---|---|
| `financial_statements.csv` | Apex Global Technologies balance sheet, income statement & cash flow inputs | Deterministic financial ratios, Altman Z-Score, working capital baseline |
| `suppliers.csv` | 6 multi-tier suppliers (`SUP-001` through `SUP-006`) across Taiwan, Japan, China, Germany, Sweden | HHI concentration, single-source detection, geographic exposure |
| `inventory_operations.csv` | Component BOM buffers, safety stock, daily burn rate, lead times, revenue impact | Days of supply, reorder points, bottleneck identification |
| `disruption_scenarios.json` | Preconfigured supplier halt, price surge, demand swing & combined shocks | Deterministic baseline vs. stressed simulation runs |
| `supplier_risk_memo.txt` | Clearly labeled synthetic risk memo referencing `SUP-001` & `PART-MCU-88` | Document upload & RAG evidence retrieval walkthrough |

---

## 2. Recommended Investigation Questions

1. *"What happens to our financial position if Pacific Silicon Foundry (SUP-001) halts deliveries for 45 days?"*
2. *"Which single-source components create the earliest production downtime bottleneck and how much quarterly revenue is exposed?"*
3. *"Compare an unmitigated 45-day semiconductor halt against activating an alternate supplier with a 20% unit cost premium and 32-day lead-time delay."*

---

## 3. Step-by-Step Interactive Walkthrough

1. Start Backend (`uvicorn backend.app.main:app --port 8000`) and Frontend (`cd frontend && npm run dev`).
2. Open `http://localhost:3000`. On first launch, click **Sign In / Setup** to register the initial **ADMIN** administrator and log in.
3. Inspect **Overview**, **Financial Intelligence** (`2.69x` Current Ratio, explicit missing-ROE disclosure), **Supplier Intelligence** (`HHI` & single-source warnings), and **Operational Intelligence** (`PART-MCU-88` bottleneck).
4. In **Data Sources**, upload `datasets/synthetic/supplier_risk_memo.txt` and run a hybrid retrieval search for `"Edge AI Microcontroller buffer"`.
5. In **Investigations**, submit question #1 above, observe the 7-agent pipeline execute (`Supervisor -> Financial/Supplier/Operational -> Scenario -> Critic -> Report`), inspect agent execution summaries, and examine verified evidence citations.
6. In **Knowledge Graph**, select `SUP-001` (*Pacific Silicon Foundry*) and click **Trace downstream paths** to visualize multi-hop propagation (`SUP-001 -> PART-MCU-88 -> Revenue & Working Capital Pressure`).
7. In **Scenario Lab**, run an unmitigated 45-day shutdown (`15 days` downtime, `-$18.75M` revenue delta) and queue a mitigated scenario for **Side-by-Side Comparison**.
8. Open **Reports** to review the synthesized executive summary, assumptions, and export structured JSON.
9. Open **Evaluation & Benchmarks** to execute the 33-case multi-configuration benchmark (`Configs A–D`), 9 scenario benchmarks, or 3 ablations and compare experiment history.
