# NexusAI — 5–7 Minute Interactive Demonstration Guide (`docs/DEMO_GUIDE.md`)

This guide provides a reproducible **5–7 minute end-to-end walkthrough** running locally in **Demo Mode** (`NEXUS_DEMO_MODE=true`) without external LLM keys, GPUs, Neo4j, or Qdrant.

> **Synthetic Data Disclosure:** *Apex Global Technologies*, its balance sheet metrics (`financial_statements.csv`), 6 suppliers (`suppliers.csv`), 5 components (`inventory_operations.csv`), scenarios (`disruption_scenarios.json`), and risk memo (`supplier_risk_memo.txt`) are **synthetic demonstration fixtures** built for repeatable engineering evaluation.

---

## Pre-Flight Startup (~45 seconds)

```bash
# Terminal 1 — Backend API (runs from repo root)
alembic upgrade head
uvicorn backend.app.main:app --port 8000

# Terminal 2 — Frontend UI
cd frontend
npm run dev
```

Open **`http://localhost:3000`** -> click **Sign In** -> register the first workspace user (assigned initial **`ADMIN`** privileges cleanly via `/api/v1/auth/bootstrap-status`).

---

## Minute 0:00–1:30 — Executive Overview & Financial Risk Analysis

1. Open **Overview**: observe the synthetic baseline banner, 6 top KPI tiles (`Total Suppliers: 6`, `High-Risk Suppliers: 3`, `Min Inventory Buffer: 16d`, `Scenario Exposure: -$18.75M`, `Financial Risk Score: 30 / 100`, `Investigations`), concentration/inventory charts, and the cross-domain propagation strip. Toggle Light / Dark theme from the header or sidebar footer to show enterprise visual polish.
2. Navigate to **Financial Intelligence**: inspect deterministic liquidity (`Current Ratio: 2.69x`, `Working Capital: $81.00M`), efficiency (`CCC: 33.8 days`), profitability, and **Altman Z-Score** (`2.36 — GREY`). Notice missing inputs (such as absent equity inputs when omitted in custom payloads) display **`Unavailable`** honestly rather than substituting `0.0`. Click any metric `?` button to inspect exact formula and derivation explanations.

---

## Minute 1:30–2:30 — Supplier Dependency & Operational Bottlenecks

3. Open **Supplier Intelligence**: inspect portfolio **HHI (`2,300.4 — MODERATE`)** and `69.2%` single-source procurement spend. Click **Pacific Silicon Foundry (`SUP-001`)** to view its `45d` lead time, `$42.50M` annual spend (`35.3%`), single-source risk flags, and 9 connected Knowledge Graph entities.
4. Open **Operational Intelligence**: examine the Days-of-Supply vs. Uncovered Lead-Time Exposure chart and identify critical bottlenecks (**Vapor Chamber Heat Sink `PART-THM-99`**, `16d` supply vs. `19d` uncovered lead-time gap; **Edge AI Microcontroller `PART-MCU-88`**, `30d` buffer with `45d` foundry lead time). Note the explicit disclosure explaining modeled normal-approximation 30-day stockout figures vs. empirical rates.

---

## Minute 2:30–4:00 — Document Upload & Cross-Domain Multi-Agent Investigation

5. Open **Data Sources**, drag and drop `datasets/synthetic/supplier_risk_memo.txt` into the upload dropzone (validated server-side via extension/null-byte/UUID isolation checks), and run a Hybrid Search for `"Pacific Silicon single source"` to inspect traceable chunk citations.
6. Press **`Ctrl+K`**, jump to **Investigations**, select the suggested question *"What happens to our financial position if our main semiconductor supplier halts deliveries for 45 days?"* scoped to **`SUP-001`** (`45` days), and click **Start Investigation**.
7. Watch the 7-stage LangGraph workflow (`Supervisor` -> `Financial` + `Supplier` + `Operational` -> `Scenario` -> `Critic Verification` -> `Report Synthesis`) complete via Server-Sent Events and inspect verified claims, evidence cards, and explicit assumptions.

---

## Minute 4:00–5:30 — Knowledge Graph Propagation & Scenario Comparison

8. Open **Knowledge Graph** (`Ctrl+K` -> `Knowledge Graph`), switch between **Overview**, **Focus**, and **Trace** modes, select **Pacific Silicon Foundry (`SUP-001`)**, and click **Trace downstream paths**: trace the exact causal chain (`SUP-001 -> PART-MCU-88 -> Edge Compute Gateway -> Working Capital / Debt Covenant`). Distinguish solid observed/calculated edges from dashed inferred relationships.
9. Open **Scenario Lab**: run the baseline **45-Day Taiwan Semiconductor Halt** (`15 days` assembly downtime, `-$18.75M` revenue delta, `2.43x` stressed current ratio), toggle **Activate Alternative Supplier** (`+20%` unit cost, `-12d` delay mitigation), click **Queue for Comparison**, and run **Compare Queued Scenarios** to quantify mitigation ROI side-by-side.

---

## Minute 5:30–6:30 — Evidence-Backed Report & Benchmark Integrity

10. Open **Reports**: inspect the Critic-verified `Executive Report`, review disclosed assumptions and prioritized mitigation actions, and click **Export JSON Report** for a machine-readable deliverable.
11. Open **Evaluation & Benchmarks**: click **Run Benchmark Evaluation** across `nexus_benchmark_v1` (33 synthetic cases) and inspect **Configs A–D**, **9 Controlled Scenarios**, and **3 Ablation Studies**, highlighting how **Graph-Enhanced Multi-Agent RAG (`Config D`)** achieves `1.0000` Path Recall and `1.0000` Contradiction Detection in local Demo Mode while transparently reporting unavailable live external token/API costs as **`N/A`**.
