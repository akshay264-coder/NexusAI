# NexusAI — Architecture & Technical Implementation Roadmap

## 1. Current Repository Assessment
- **Repository:** `https://github.com/akshay264-coder/NexusAI`
- **Initial State:** Single branch `main`, initial commit with basic `.gitignore`, standard MIT `LICENSE`, and a 1-line `README.md`.
- **System Environment:**
  - Python: `3.13.5`
  - Package Managers: `pip 25.1.1`, `uv 0.11.23`
  - Node.js: `v24.20.0` (with `npm 11.19.0`)
  - OS: Windows 11
- **Assessment of What Exists vs. What Needs to Be Built:**
  - *Existing:* Git repository structure, MIT license, standard `.gitignore`.
  - *To Build:* Everything else — the entire multi-agent LangGraph system, FastAPI backend, deterministic financial/supply-chain/operational engines, knowledge graph layer (Neo4j / NetworkX graph engine), RAG pipeline (Qdrant / local vector abstraction), React + TypeScript + Vite frontend, evaluation suite, and synthetic datasets.

---

## 2. Architecture Proposal

NexusAI adopts an **Asynchronous Multi-Agent Decision-Support Architecture** grounded in deterministic computation and stateful graph coordination.

```
+-----------------------------------------------------------------------------------+
|                                  USER / CLIENT                                    |
|             React 18 + TypeScript + Vite + Tailwind CSS + Recharts + React Flow   |
+-----------------------------------------------------------------------------------+
                                        | (REST + SSE / WebSocket)
+-----------------------------------------------------------------------------------+
|                              FASTAPI API GATEWAY                                  |
|   - Authentication & Rate Limiting                                                |
|   - File Ingestion & Parser (CSV, PDF, JSON)                                      |
|   - Investigation Management & State Streaming                                    |
|   - Scenario Engine Trigger & Graph Queries                                       |
+-----------------------------------------------------------------------------------+
                                        |
+-----------------------------------------------------------------------------------+
|                        LANGGRAPH MULTI-AGENT ORCHESTRATION                        |
|                                                                                   |
|                               +------------------+                                |
|                               | Supervisor Agent |                                |
|                               +--------+---------+                                |
|                                        |                                          |
|         +----------------+-------------+-------------+-----------------+          |
|         |                |                           |                 |          |
|  +------v------+  +------v------+             +------v------+   +------v------+   |
|  |  Financial  |  |  Supplier   |             | Operational |   |  Scenario   |   |
|  | Intelligence|  | Intelligence|             | Intelligence|   | Simulation  |   |
|  +------+------+  +------+------+             +------+------+   +------+------+   |
|         |                |                           |                 |          |
|         +----------------+-------------+-------------+-----------------+          |
|                                        |                                          |
|                               +--------v---------+                                |
|                               |   Critic Agent   | (Verification & Evidence Gate) |
|                               +--------+---------+                                |
|                                        |                                          |
|                               +--------v---------+                                |
|                               |   Report Agent   | (Synthesis & Executive Export) |
|                               +------------------+                                |
+-----------------------------------------------------------------------------------+
                                        |
+-----------------------------------------------------------------------------------+
|                      DOMAIN ENGINES & DATA GROUNDING (Python)                     |
|  - Deterministic Financial Math (Liquidity, Alt-Z, DSI, DSO, Cash Conversion)    |
|  - Supply Chain Graph Propagation (BOM, Tier-1..N, Lead Times, Bottlenecks)       |
|  - Operational Physics & Shock Simulator (Monte Carlo, Inventory Decay)           |
|  - Evidence Grounding Engine (Fact checking, citation pairing, audit logs)        |
+-----------------------------------------------------------------------------------+
                                        |
+-----------------------------------------------------------------------------------+
|                                PERSISTENCE LAYER                                  |
|  1. Relational DB: PostgreSQL (or SQLite local) -> Investigations, Runs, Users    |
|  2. Knowledge Graph: Neo4j (or In-Memory NetworkX) -> Supplier/Product Entities   |
|  3. Vector DB: Qdrant (or In-Memory Faiss/Cosine) -> Contract & 10-K Embeddings   |
|  4. Cache & Task Queue: Redis (or Async In-Process Queue)                         |
+-----------------------------------------------------------------------------------+
```

---

## 3. Detailed Component Breakdown

### A. Backend (`backend/app/`)
- `core/`: Application settings (Pydantic), logging, security, database sessions, mock engine modes.
- `models/`: SQLAlchemy ORM models (Investigation, AgentTask, EvidenceItem, ScenarioRun, Feedback, Report).
- `schemas/`: Pydantic V2 schemas for request/response payloads, state tokens, agent messages.
- `api/v1/`:
  - `health.py`: System readiness, database probes, model provider health.
  - `investigations.py`: Investigation lifecycle, status, agent step streaming.
  - `data.py`: File uploads, public connector syncs (SEC EDGAR, UN Comtrade, Open Supply Hub).
  - `scenarios.py`: What-if simulation parameters, execution, sensitivity matrices.
  - `graph.py`: Knowledge graph queries, node/edge lookups, path tracing.
  - `reports.py`: Generated intelligence reports, PDF downloads.
  - `evaluation.py`: Benchmark runner, baseline comparisons, evaluation dashboard metrics.
- `agents/`:
  - `supervisor.py`: Task decomposition, DAG generation, delegation, state fusion, termination criteria.
  - `financial_agent.py`: Quantitative liquidity, solvency, operating cycle, cash runway, credit risk.
  - `supplier_agent.py`: Concentration index (HHI), single-source vulnerability, geographic clustering.
  - `operational_agent.py`: Stockout buffer days, logistics routing delays, plant capacity constraints.
  - `scenario_agent.py`: Deterministic shock engine runner, parameter variation, counterfactual comparisons.
  - `critic_agent.py`: Claim-to-evidence checker, contradictory finding detection, numerical consistency checks.
  - `report_agent.py`: Structured JSON and PDF synthesis, executive summaries, prioritized action matrices.
- `simulation/`:
  - Pure Python deterministic simulation engine with formulas for inventory depletion, production stalling, revenue loss, and cash burn.
- `knowledge_graph/`:
  - Entity-relationship graph mapping: `Company -[SUPPLIES]-> Material -[USED_IN]-> Product -[GENERATES]-> Revenue`.
  - Path-finding algorithms for cascading disruption detection.
- `rag/`:
  - Document chunking, metadata extraction, embedding generation, semantic retrieval with source tracking.
- `evaluation/`:
  - Benchmark framework executing Single-Agent LLM vs Multi-Agent NexusAI vs Deterministic baseline.

### B. Frontend (`frontend/src/`)
- `pages/`:
  1. `OverviewDashboard`: Top-level enterprise risk index, active investigations, risk heatmaps.
  2. `InvestigationWorkspace`: Upload datasets, query prompt, start investigation, live status.
  3. `AgentCommandCenter`: Agent topology, active tasks, timeline, inter-agent messages, token counters.
  4. `FinancialIntelligence`: Ratio analysis, cash conversion cycle, debt profile, financial exposure.
  5. `SupplyChainIntelligence`: Geographic supplier maps, concentration metrics, single-source alerts.
  6. `ScenarioLab`: Interactive what-if sliders, disruption duration, baseline vs shock comparison charts.
  7. `KnowledgeGraphExplorer`: Interactive React Flow / graph visualization of cross-domain dependencies.
  8. `EvidenceExplorer`: Audit trail, cited document snippets, confidence scores, contested claims.
  9. `IntelligenceReports`: Formatted executive briefs, action items with human approval toggles, PDF download.
  10. `Settings`: LLM provider toggles (Demo/Mock, OpenAI, Anthropic, Ollama), API keys, health diagnostics.

---

## 4. Database Schema Proposal

### Relational Schema (SQLAlchemy):
```sql
-- Investigations
CREATE TABLE investigations (
    id VARCHAR(36) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    target_entity VARCHAR(255) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'CREATED', -- CREATED, RUNNING, COMPLETED, FAILED
    risk_level VARCHAR(20),                        -- LOW, MEDIUM, HIGH, CRITICAL
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Agent Task Executions
CREATE TABLE agent_tasks (
    id VARCHAR(36) PRIMARY KEY,
    investigation_id VARCHAR(36) REFERENCES investigations(id),
    agent_name VARCHAR(100) NOT NULL,
    task_description TEXT NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'PENDING', -- PENDING, EXECUTING, COMPLETED, REJECTED
    input_data JSON,
    output_data JSON,
    confidence_score FLOAT,
    started_at TIMESTAMP WITH TIME ZONE,
    completed_at TIMESTAMP WITH TIME ZONE
);

-- Evidence Store
CREATE TABLE evidence_items (
    id VARCHAR(36) PRIMARY KEY,
    investigation_id VARCHAR(36) REFERENCES investigations(id),
    source_type VARCHAR(100) NOT NULL, -- 10-K, CONTRACT, ERP_CSV, TRADE_DATA
    source_name VARCHAR(255) NOT NULL,
    page_or_row VARCHAR(50),
    extracted_text TEXT NOT NULL,
    entity_associated VARCHAR(255),
    verification_status VARCHAR(50) DEFAULT 'UNVERIFIED', -- VERIFIED, CONTESTED, REJECTED
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Simulation Runs
CREATE TABLE simulation_runs (
    id VARCHAR(36) PRIMARY KEY,
    investigation_id VARCHAR(36) REFERENCES investigations(id),
    scenario_type VARCHAR(100) NOT NULL, -- SUPPLIER_FAILURE, LOGISTICS_CHOKE, RAW_MATERIAL_SURGE
    parameters JSON NOT NULL,
    baseline_metrics JSON NOT NULL,
    shocked_metrics JSON NOT NULL,
    delta_metrics JSON NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Recommendations & Human Decisions
CREATE TABLE recommendations (
    id VARCHAR(36) PRIMARY KEY,
    investigation_id VARCHAR(36) REFERENCES investigations(id),
    priority VARCHAR(20) NOT NULL, -- HIGH, MEDIUM, LOW
    action_title VARCHAR(255) NOT NULL,
    action_details TEXT NOT NULL,
    estimated_cost_usd FLOAT,
    estimated_risk_reduction FLOAT,
    status VARCHAR(50) DEFAULT 'PENDING_APPROVAL', -- PENDING_APPROVAL, APPROVED, REJECTED
    approved_by VARCHAR(100),
    decision_notes TEXT,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
```

---

## 5. Agent Workflow Diagram (LangGraph)

```mermaid
flowchart TD
    Start([User Initiates Investigation]) --> Supervisor[Agent 1: Supervisor Agent]
    
    Supervisor -->|Subtask: Financial Analysis| FinAgent[Agent 2: Financial Intelligence Agent]
    Supervisor -->|Subtask: Supplier Dependency| SuppAgent[Agent 3: Supplier Intelligence Agent]
    Supervisor -->|Subtask: Operations & Inventory| OpsAgent[Agent 4: Operational Intelligence Agent]
    
    FinAgent -->|Deterministic Ratios & Exposure| StateAgg[Shared State Aggregator]
    SuppAgent -->|HHI, Single Source & Geo Risk| StateAgg
    OpsAgent -->|Stockout Days & Buffer Runways| StateAgg
    
    StateAgg --> SimAgent[Agent 5: Scenario Simulation Agent]
    SimAgent -->|Disruption Propagation & What-If Delta| CriticAgent[Agent 6: Critic / Verification Agent]
    
    CriticAgent -->|Contradiction Detected / Low Evidence| Supervisor
    CriticAgent -->|All Findings Verified & Grounded| ReportAgent[Agent 7: Intelligence Report Agent]
    
    ReportAgent --> EndReport([Structured Report & Downloadable PDF])
```

---

## 6. API Endpoint Plan

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/v1/health` | Health & demo status check |
| `GET` | `/api/v1/health/ready` | Readiness check of database, models, and disk |
| `POST` | `/api/v1/investigations` | Create & launch a new multi-agent investigation |
| `GET` | `/api/v1/investigations` | List historical investigations |
| `GET` | `/api/v1/investigations/{id}` | Get full investigation details & state |
| `GET` | `/api/v1/investigations/{id}/stream` | SSE stream of real-time agent thought logs |
| `POST` | `/api/v1/data/upload` | Ingest CSV, JSON, or PDF document |
| `GET` | `/api/v1/data/datasets` | List available synthetic and uploaded datasets |
| `POST` | `/api/v1/data/connectors/{source}/sync` | Ingest public datasets (SEC, UN Comtrade, etc.) |
| `POST` | `/api/v1/scenarios/run` | Execute deterministic what-if disruption simulation |
| `GET` | `/api/v1/graph/topology` | Fetch complete knowledge graph nodes & edges |
| `GET` | `/api/v1/graph/trace/{entity_id}` | Trace cascading risk propagation path |
| `GET` | `/api/v1/evidence/{investigation_id}` | Retrieve cited evidence snippets and audit trail |
| `GET` | `/api/v1/reports/{investigation_id}` | Retrieve executive report JSON |
| `GET` | `/api/v1/reports/{investigation_id}/pdf` | Generate and stream downloadable PDF report |
| `POST` | `/api/v1/recommendations/{id}/decision` | Human-in-the-loop approve/reject action |
| `POST` | `/api/v1/evaluation/run` | Run benchmark: Single-Agent vs Multi-Agent vs Deterministic |
| `GET` | `/api/v1/evaluation/results` | Fetch benchmark accuracy, latency, and cost results |

---

## 7. Frontend Page Plan

1. **Overview Dashboard (`/`)**: High-level risk score gauge, operational health breakdown, active investigation summary cards, recent risk events timeline.
2. **Investigation Workspace (`/investigations`)**: Interactive form to select target company, upload supply chain/financial files, enter investigation objective, and trigger the workflow.
3. **Agent Command Center (`/command-center`)**: Visual LangGraph topology with live agent status pulses (idle, thinking, verifying, done), agent step logs, and message exchange explorer.
4. **Financial Intelligence (`/financial`)**: DuPont analysis cards, liquidity (Current, Quick, Cash) dials, Altman Z-Score solvency indicator, cash conversion cycle breakdown.
5. **Supply Chain Intelligence (`/supply-chain`)**: Interactive supplier network graph, HHI concentration gauge, geographic risk map, single-source dependency alert table.
6. **Scenario Simulation Lab (`/scenarios`)**: Parameter adjustment sliders (disruption days, price surge %, demand swing %), dual-run comparison charts (Revenue, Net Income, Stockout Date).
7. **Knowledge Graph Explorer (`/graph`)**: Interactive React Flow canvas with node inspection (Supplier -> Part -> Assembly -> Product -> Customer) and path highlight for cascading failure.
8. **Evidence Explorer (`/evidence`)**: Audit matrix showing claim, source document, exact snippet, page/line number, confidence rating, and critic verification badge.
9. **Intelligence Reports (`/reports`)**: Clean executive summary view, prioritized mitigation recommendations with "Approve" / "Reject" HITL action buttons, and "Export PDF" button.
10. **Settings (`/settings`)**: Provider switch (Mock / Local Ollama / OpenAI / Anthropic), database connectivity indicator, synthetic dataset reset tool.

---

## 8. Development Milestone Checklist

- [x] **Milestone 0: Inspection & Planning**
- [x] **Milestone 1: Backend & Data Foundation (Phase 1)**
  - Backend structure, environment configuration, SQLite/Postgres DB setup.
  - Core FastAPI application with health check endpoints.
  - Realistic enterprise synthetic datasets generator (Acme Electronics supply chain & financials).
  - Frontend React + TypeScript + Vite + Tailwind CSS scaffolding.
  - Phase 1 unit tests passing.
- [x] **Milestone 2: Intelligence Engine (Phase 2)**
  - Deterministic financial calculation library.
  - Supplier dependency & HHI concentration engine.
  - Operational buffer & inventory depletion engine.
  - Deterministic simulation mathematics.
- [x] **Milestone 3: LangGraph Agent Orchestration (Phase 3)**
  - Supervisor state machine, task distribution.
  - 6 specialist agent implementations.
  - Critic verification rules and anti-hallucination guardrails.
- [x] **Milestone 4: RAG & Data Connectors (Phase 4)**
  - Document ingestion, chunking, metadata extraction.
  - Vector storage & retrieval pipeline with source tracking.
- [x] **Milestone 5: Knowledge Graph & Cross-Domain Engine (Phase 5)**
  - Typed node/edge schemas, entity resolution, dynamic NetworkX graph with JSON persistence, provenance tracking, multi-hop traversal, scenario comparison, and Graph/Scenario APIs.
- [x] **Milestone 6: Frontend Development & Integration (Phase 6)**
  - 10 complete enterprise screens matching dark navy/charcoal design system.
  - Interactive charts, React Flow graphs, real-time agent status streaming.
- [x] **Milestone 7: Evaluation Framework & Benchmarks (Phase 7)**
  - Comparison runner (Deterministic Baseline vs Single-Agent RAG vs Multi-Agent RAG vs Graph-Enhanced Multi-Agent RAG).
  - Quantitative benchmark metrics, 9 scenario benchmarks, 3 ablation studies, persistent Experiment Registry, and Frontend Evaluation workspace.
- [x] **Milestone 8: Docker, Hardening & Final Documentation (Phase 8)**
  - Argon2id + JWT rotation/revocation, server-side RBAC, hardened upload pipeline, Alembic migrations, persistent `BackgroundJob` + `DocumentRecord`, fail-closed LLM provider validation, structured JSON request logging, route-level React lazy code splitting, multi-stage Dockerfiles + Compose, backup/restore script, and Phase 8 security/deployment documentation.
- [x] **Milestone 9: Final Validation, Portfolio Release & UI Verification (Phase 9)**
  - Bootstrap administrator API + React UI setup flow (`bootstrap-status`, `nexus:auth-required`), cross-investigation PostgreSQL-safe evidence/recommendation ID deduplication, complete 22-step E2E user journey + security boundary + backup tamper tests, live headless Chrome walkthrough & real UI screenshots (`docs/screenshots/`), modular `docs/` technical specifications, `DEMO_GUIDE.md`, `docs/PROJECT_WALKTHROUGH.md`, and portfolio `README.md`.

---

## 9. Risks and Technical Limitations

1. **Hardware & External API Dependency:**
   - *Risk:* Heavy reliance on paid LLM APIs or local GPU setups limits reproducibility.
   - *Mitigation:* Implement a first-class `DeterministicMockEngine` and `NEXUS_DEMO_MODE=true` toggle. Every agent can execute deterministic semantic reasoning and mathematical proofs without requiring paid keys or high-end GPUs.
2. **Arithmetic Hallucinations in LLMs:**
   - *Risk:* LLMs frequently make subtle mathematical errors when calculating financial ratios or stockout curves.
   - *Mitigation:* Strict policy: Zero LLM math. All numbers, ratios, financial forecasts, and simulation deltas are computed exclusively via deterministic Python modules; LLMs are solely responsible for qualitative interpretation and structured synthesis.
3. **Database Availability:**
   - *Risk:* User may not have Neo4j, Qdrant, or PostgreSQL daemons running locally.
   - *Mitigation:* Implement graceful dual-mode storage adapters: PostgreSQL with SQLite fallback, Qdrant with local vector cosine fallback, and Neo4j with NetworkX in-memory graph fallback.

---

## 10. Exact Implementation Sequence

1. **Phase 1 (Starting Now):**
   - Create directory skeleton: `backend/`, `frontend/`, `datasets/`, `docs/`, `scripts/`.
   - Setup backend dependencies (`pyproject.toml` / `requirements.txt`).
   - Implement `backend/app/core/config.py` and `.env.example`.
   - Implement SQLAlchemy database models and engine abstraction with SQLite/Postgres support.
   - Implement synthetic data generator script creating realistic enterprise supply chain & financial datasets.
   - Implement FastAPI application with health check endpoints.
   - Initialize Vite + React + TypeScript + Tailwind frontend skeleton.
   - Execute unit tests for Phase 1 and update `DEVELOPMENT_PROGRESS.md`.

---

## 11. Phase 5: Knowledge Graph & Scenario Intelligence Architecture

```mermaid
flowchart LR
    DS["Data Sources (CSV, RAG, Connectors)"] --> ER["Entity Resolution"]
    ER --> KG["Knowledge Graph (NetworkX + JSON Persistence)"]
    KG --> RP["Cross-Domain Risk Propagation"]
    RP --> SS["Scenario Simulation & Comparison"]
    SS --> MA["Multi-Agent Analysis (LangGraph)"]
    MA --> CV["Critic Verification (Provenance & Arithmetic)"]
    CV --> FR["Final Report"]
```

- **Entity Resolution (`backend/app/graph/resolution.py`):** Deterministic-first resolution (external ID -> canonical ID -> normalized legal name -> alias -> conservative fuzzy review) with collision and duplicate detection.
- **Provenance Model (`EdgeProvenance`):** Distinguishes `SOURCE_SUPPORTED`, `CALCULATED`, `INFERRED`, and `ASSUMED` relationships, preserving `evidence_id`, `source_doc_id`, `rag_chunk_id`, `connector_source`, and `supporting_text`.
- **Persistence & Limitations:** Uses an in-memory NetworkX `DiGraph` backed by versioned JSON serialization (`data/knowledge_graph.json`). Neo4j settings are configured in `config.py` for future optional deployment, while local execution runs with zero external database dependencies.
