# NexusAI — Multi-Agent Financial & Supply Chain Risk Intelligence

> **Connecting Financial Intelligence with Supply Chain Decisions.**

[![CI](https://github.com/akshay264-coder/NexusAI/actions/workflows/ci.yml/badge.svg)](https://github.com/akshay264-coder/NexusAI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6.svg)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC.svg)](https://tailwindcss.com/)

---

## 1. Project Overview

**NexusAI** is an end-to-end **Multi-Agent Financial & Supply Chain Risk Intelligence Platform**. It integrates deterministic corporate financial analytics, multi-tier supplier concentration math, operational inventory bottleneck modeling, a typed **NetworkX Knowledge Graph**, evidence-grounded **RAG**, and a coordinated **LangGraph multi-agent system** inside a hardened **FastAPI + React** application.

All bundled enterprise figures, supplier profiles, inventory records, and risk memos represent clearly labeled **synthetic demonstration data** (*Apex Global Technologies*) designed for reproducible local exploration and benchmarking without paid APIs or GPUs.

---

## 2. Problem Statement & Why Finance + Supply Chain

In most organizations, **corporate finance** (liquidity ratios, debt covenants, working capital) and **supply chain operations** (single-source exposure, inventory days-of-supply, lead times) are monitored in separate tools. In practice, physical supply chain shocks propagate straight onto the balance sheet:

```text
Supplier Shutdown ──▶ Component Shortage ──▶ Inventory Depletion ──▶ Assembly Downtime
        ──▶ Revenue Exposure ──▶ Working Capital Compression ──▶ Liquidity / Covenant Pressure
```

NexusAI automates this cross-domain reasoning chain while strictly separating **deterministic Python math** from **evidence-backed LLM explanation** and **Critic verification**.

---

## 3. Core Capabilities & Domain Engines

1. **Financial, Supplier & Operational Intelligence:** Computes corporate ratios & Altman Z-Score (without fabricating missing inputs), supplier Herfindahl-Hirschman Index (HHI) & single-source exposure, and inventory Days-of-Supply & assembly bottlenecks in deterministic Python.
2. **Cross-Domain Multi-Agent Investigations:** Asks natural-language risk questions and orchestrates 7 LangGraph agents (`Supervisor`, `Financial`, `Supplier`, `Operational`, `Scenario`, `Critic`, `Report`) with SSE progress streaming and Critic verification.
3. **Dynamic Knowledge Graph & Propagation:** Resolves entities and traverses multi-hop dependency chains (`SUP-001` -> `PART-MCU-88` -> `Edge Compute Gateway` -> Liquidity Pressure) with evidence provenance (`SOURCE_SUPPORTED`, `CALCULATED`, `INFERRED`, `ASSUMED`).
4. **Scenario Stress Simulation:** Compares baseline vs. disrupted outcomes across supplier halts, material surges, freight shocks, demand swings, and alternate supplier mitigation.
5. **RAG & Reproducible Benchmarking:** Ingests PDF/CSV/JSON/TXT/MD via table-preserving chunking + hybrid retrieval, and benchmarks Deterministic Baseline vs. Single-Agent RAG vs. Multi-Agent RAG vs. Graph-Enhanced Multi-Agent RAG across 33 controlled synthetic cases.

---

## 4. System Architecture & Data Flow

```mermaid
flowchart TB
    UI["React + Vite + Tailwind UI (11 Lazy Workspaces)"] -->|JWT Bearer / HttpOnly Cookie| SEC["Security Middleware (CORS, 413 Cap, Rate Limit, X-Request-ID)"]
    SEC --> API["FastAPI v1 Endpoints (/auth, /analytics, /investigations, /documents, /graph, /scenarios, /evaluation, /jobs)"]

    API --> LG["LangGraph Multi-Agent Workflow"]
    API --> DET["Deterministic Engines (Financial, Supplier, Operational, Simulation)"]
    API --> KG["NetworkX Knowledge Graph & Entity Resolver"]
    API --> RAG["Document Ingestion & Hybrid Retrieval"]
    API --> EVAL["Evaluation & Experiment Registry"]

    LG --> DET
    LG --> KG
    LG --> RAG
    LG --> LLM["Hardened LLM Provider (Demo / OpenAI / Anthropic / Ollama)"]

    API --> DB["SQLAlchemy + Alembic (SQLite / Optional PostgreSQL)"]
    KG --> GRAPHFILE["Persisted Graph JSON (data/knowledge_graph.json)"]
    API --> UPLOADDIR["UUID-Isolated Uploads (data/uploads)"]
```

- **Multi-Agent Architecture:** Detailed in [docs/multi_agent_architecture.md](docs/multi_agent_architecture.md).
- **Knowledge Graph & Propagation:** Detailed in [docs/knowledge_graph.md](docs/knowledge_graph.md).
- **RAG & Evidence Provenance:** Detailed in [docs/rag_pipeline.md](docs/rag_pipeline.md).
- **System Overview & Walkthrough:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md) (5–7 minute demonstration script).

---

## 5. Technology Stack

- **Backend:** Python 3.11+, FastAPI, LangGraph, Pydantic v2, SQLAlchemy, Alembic, NetworkX, Pandas, NumPy, `pypdf`
- **Security:** Argon2id (`argon2-cffi`), `PyJWT` (access/refresh rotation & DB JTI revocation), RBAC (`ADMIN` / `ANALYST` / `VIEWER`), Upload magic-byte & path-traversal validation
- **Frontend:** React 18, TypeScript, Vite (route-level `React.lazy` code splitting), Tailwind CSS, Recharts, React Flow, **Enterprise Light (Default) & Dark Theme** (`ThemeProvider` + CSS custom properties), `Inter` / `JetBrains Mono` typography (`tabular-nums`), and `Ctrl+K` Quick Jump `CommandPalette`
- **AI / Retrieval Abstraction:** Deterministic Demo Mode (`NEXUS_DEMO_MODE=true`), OpenAI-compatible, Anthropic-compatible, Ollama local provider, Qdrant vector store with local hybrid fallback
- **Testing & Ops:** Pytest, Vitest, Dockerfiles, Docker Compose, SHA-256 checksummed `scripts/backup_restore.py`

---

## 6. Setup, Environment & Docker Deployment

### Local Development (Two-Terminal SQLite Demo Mode)
```bash
# 1. Install backend dependencies & run migrations
pip install -r backend/requirements.txt
alembic upgrade head

# 2. Start FastAPI backend (runs out-of-the-box in Demo Mode without paid API keys)
uvicorn backend.app.main:app --reload --port 8000

# 3. Build & run React frontend (separate terminal)
cd frontend
npm ci
npm run build
npm run dev
```
Open **`http://localhost:3000`** -> click **Sign In** to register the initial **ADMIN** administrator and follow the 5–7 minute walkthrough in [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md).

### One-Command Docker Compose Startup (PostgreSQL 16 + Optional Ollama)
```bash
# Core stack: PostgreSQL 16 + FastAPI backend (:8000) + Nginx React frontend (:3000)
docker compose up --build -d

# Include optional local Ollama LLM container (:11434)
docker compose --profile local-llm up --build -d
# Pull a lightweight CPU-friendly model once Ollama is running:
docker compose exec ollama ollama pull qwen2.5:1.5b
```
*(In `docker-compose.yml`, `db` exposes PostgreSQL 16 internally with named volume `nexusai_pgdata`, `backend` runs `alembic upgrade head` automatically once `db` is healthy, and `frontend` serves the built SPA on `http://localhost:3000` with SSE-safe `/api/` proxying to `backend:8000`. Override `SECRET_KEY` and `POSTGRES_PASSWORD` in `.env` for non-local deployments.)*

### Environment Configuration
Copy `.env.example` to `.env` before customizing `SECRET_KEY`, `DATABASE_URL`, `ALLOWED_ORIGINS`, `COOKIE_SECURE`, or optional LLM settings (`LLM_MODE=demo|ollama|cloud`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `CLOUD_PROVIDER=gemini|openai|groq|anthropic`, `GEMINI_API_KEY`, `OPENAI_API_KEY`, `GROQ_API_KEY`, `ANTHROPIC_API_KEY`). Keep `ALLOW_LIVE_FALLBACK_TO_DEMO=false` in live environments so provider errors fail explicitly. You can also switch between **Demo**, **Local (Ollama)**, and **Cloud** live at runtime from the header/Settings switcher without restarting.

### Deployment Reference
See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) and [docs/deployment.md](docs/deployment.md) for backup/recovery and hardening details.

---

## 7. API Endpoints Summary

Interactive OpenAPI docs are available at `http://localhost:8000/docs`. Major endpoint groups under `/api/v1`:
- `/auth/*`: `bootstrap-status`, `register`, `login`, `refresh`, `logout`, `me`, `PATCH /users/{id}/role`
- `/analytics/*`: `financial`, `suppliers`, `operational`, `simulation`, `propagation`, `datasets/default`
- `/investigations/*`: create, list, run, status, agents, results, SSE `/stream`
- `/documents/*` & `/retrieval/search`, `/evidence/{investigation_id}`, `/connectors/*`
- `/graph/*` (`topology`, `statistics`, `nodes/{id}`, `trace/{id}`, `build`, `resolve`, `subgraph`) & `/scenarios/*` (`run`, `compare`, `history/{id}`)
- `/evaluation/*` (`datasets`, `cases`, `run`, `experiments`, `scenarios/run`, `ablations/run`) & `/jobs/*`

---

## 8. Evaluation Methodology & Measured Benchmark Results

All benchmark evaluations compare 4 controlled configurations across **33 synthetic enterprise cases** (`nexus_benchmark_v1`, `NEXUS_DEMO_MODE=true`, executed in-process on Python 3.13 without external LLM network latency). Full methodology & metric formulas: [docs/EVALUATION_METHODOLOGY.md](docs/EVALUATION_METHODOLOGY.md) and [PHASE_7_EVALUATION_REPORT.md](PHASE_7_EVALUATION_REPORT.md).

| Configuration | Completion | Numerical Acc | Retrieval R@3 | Path Recall | Citation Cov | Contradiction Det | Avg Latency (ms) | Overall |
|---|---|---|---|---|---|---|---|---|
| `CONFIG_A_DETERMINISTIC` | 1.00 | 1.0000 | 0.0000 | N/A | 0.0000 | N/A | 1.04 | **0.4800** |
| `CONFIG_B_SINGLE_AGENT_RAG` | 1.00 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | 0.68 | **0.3586** |
| `CONFIG_C_MULTI_AGENT_RAG` | 1.00 | 0.8214 | 1.0000 | 0.0000 | 1.0000 | 0.5000 | 11.37 | **0.8506** |
| `CONFIG_D_GRAPH_MULTI_AGENT_RAG` | 1.00 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 14.96 | **0.9668** |

*Important Disclosure:* Above benchmark scores reflect controlled deterministic demo-mode runs on synthetic fixtures; live paid OpenAI/Anthropic/Ollama trials were **not executed** because live API credentials are absent in this environment.

---

## 9. Security Capabilities

Documented in [docs/SECURITY.md](docs/SECURITY.md) and validated in [PHASE_9_SECURITY_VALIDATION.md](PHASE_9_SECURITY_VALIDATION.md): Argon2id password hashing, JWT refresh rotation & database JTI revocation, first-user bootstrap `ADMIN` + mass-assignment guard (`403`), server-side RBAC across `ADMIN`/`ANALYST`/`VIEWER` (including evaluation comparison endpoints), magic-byte PDF/JSON/null-byte upload validation with UUID isolation, security headers, 26 MB payload limit (`413`), sliding-window IP rate limiting (`429`), strict CORS, and SHA-256 verified backups.

---

## 10. Screenshots

*Captured from a live local Chrome session driving the running FastAPI backend and React frontend in Demo Mode:*

### Overview Command Dashboard (Light Default & Dark Mode)
![NexusAI Overview Light](docs/screenshots/ui_ux/overview-light.png)
![NexusAI Overview Dark](docs/screenshots/ui_ux/overview-dark.png)

### Multi-Agent Investigation Workspace
![NexusAI Investigations](docs/screenshots/ui_ux/investigations.png)

### Financial, Supplier & Operational Intelligence
![NexusAI Financial Intelligence](docs/screenshots/ui_ux/financial.png)
![NexusAI Supplier Intelligence](docs/screenshots/ui_ux/suppliers.png)
![NexusAI Operational Intelligence](docs/screenshots/ui_ux/operations.png)

### Dynamic Knowledge Graph Explorer & Scenario Simulation Lab
![NexusAI Knowledge Graph](docs/screenshots/ui_ux/knowledge-graph.png)
![NexusAI Scenario Lab](docs/screenshots/ui_ux/scenario-lab.png)

### Evaluation, Reports, Data Sources & Mobile Responsive Shell
![NexusAI Evaluation](docs/screenshots/ui_ux/evaluation.png)
![NexusAI Reports](docs/screenshots/ui_ux/reports.png)
![NexusAI Data Sources](docs/screenshots/ui_ux/data-sources.png)
![NexusAI Mobile Overview](docs/screenshots/ui_ux/mobile-overview.png)

---

## 11. Known Limitations, Release Docs & Future Improvements

Full disclosure in [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md):
- **Unexecuted Live Runtimes:** Docker Compose execution (`docker` binary unavailable), live PostgreSQL integration (`psql`/server unavailable), live external LLM trials (`OPENAI_API_KEY`/`ANTHROPIC_API_KEY`/`ollama` unavailable), and screen-reader software testing were not executed locally.
- **Synthetic Data Scope:** Preloaded enterprise datasets and benchmark cases are synthetic and must not be mistaken for real corporate filings.
- **Future Work:** Run repeated (`N >= 5`) stochastic evaluations on hosted frontier and local Ollama models, back in-process rate limiting with Redis for multi-worker horizontal scaling, and expand connector adapters to authenticated live SEC/trade feeds.

---

## 12. License & Release Artifacts

Released under the [MIT License](LICENSE).
Track project history & audit verification in [DEVELOPMENT_PROGRESS.md](DEVELOPMENT_PROGRESS.md), [docs/RELEASE_NOTES.md](docs/RELEASE_NOTES.md), [docs/FINAL_RELEASE_AUDIT.md](docs/FINAL_RELEASE_AUDIT.md), and [docs/FINAL_RELEASE_REPORT.md](docs/FINAL_RELEASE_REPORT.md).
