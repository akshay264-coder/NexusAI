# NexusAI — Complete Local Runtime Validation Report (`docs/LOCAL_RUNTIME_VALIDATION.md`)

**Validation Date:** 2026-12-11
**Baseline Commit:** `4fbb04b` (`release: complete final audit, security hardening, and portfolio docs`)
**Reference Environment Audit:** [LOCAL_ENVIRONMENT_REPORT.md](LOCAL_ENVIRONMENT_REPORT.md)

---

## 1. Detected Local Hardware & Software Environment

| Component | Detected State |
|---|---|
| **OS & Virtualization** | Windows host + WSL2 (`Ubuntu`) |
| **Memory & CPU (Measured)** | **7.68 GB** total physical RAM (`0.80 GB` free initially), **8 logical CPU cores** |
| **Disk Space (Measured)** | **13.57 GB** free on `C:\` initially (`12.96 GB` free post-validation cleanup) |
| **Python / Node / Git** | `Python 3.13.5` (`.venv` created with `--system-site-packages`), `Node v24.20.0`, `npm 11.19.0`, `Git 2.54.0.windows.1` |
| **Docker** | Windows Docker Desktop **Not Installed**; WSL `Ubuntu` **Docker Engine `29.1.3`** running (`docker compose` plugin absent) |
| **PostgreSQL / Ollama** | Neither installed natively on Windows nor in WSL `Ubuntu` |
| **External LLM Keys** | `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OLLAMA_BASE_URL` unset |

---

## 2. Classification Matrix (Honest Verification Status)

| Subsystem / Capability | Classification | Evidence & Scope |
|---|---|---|
| **Local Python `.venv` + SQLite Stack** | **VERIFIED LOCALLY** | `.venv` + `.env` (git-ignored) + `alembic upgrade head` -> `data/nexusai.db`; FastAPI (`127.0.0.1:8000`) + Vite (`127.0.0.1:3000`) live browser & API sweep passed (`0` console errors) |
| **PostgreSQL 16 + Alembic Migrations** | **VERIFIED LOCALLY** | Added `psycopg2-binary>=2.9.9` (`2.8 MB` wheel), ran `alembic upgrade head` (`001_baseline` + `002_widen_page_or_row`), verified live `users`, `investigations`, `agent_tasks`, `evidence_items`, `recommendations`, `documents`, `experiment_runs`, `background_jobs` persistence against `postgres:16-alpine` |
| **Container Build, Bridge Networking & Nginx Proxy** | **VERIFIED LOCALLY** | Built `backend/Dockerfile` & `frontend/Dockerfile` via WSL Docker Engine `29.1.3`; wired `nexusai-pg-val` + `nexusai-be-val` + `nexusai-fe-val` (`nginx:1.27-alpine` on `:8080`); verified `/api/v1/health`, registration, and container restart persistence |
| **Financial, Supplier, Operational & Scenario Math** | **VERIFIED LOCALLY** | Deterministic endpoints (`/analytics/*`, `/scenarios/compare`, `/graph/trace/SUP-001`) matched independently calculated metrics on synthetic enterprise fixtures |
| **Multi-Agent Investigation, RAG & Evaluation** | **VERIFIED IN DEMO MODE** | Completed end-to-end 7-agent workflow, document upload/hybrid retrieval, Critic gate, and `nexus_benchmark_v1` (`CONFIG_A=0.4800`, `CONFIG_D=0.9668`) under `NEXUS_DEMO_MODE=true` |
| **Live External LLM Execution (OpenAI / Anthropic / Ollama)** | **NOT VERIFIED** (`Fail-Closed Verified`) | No API keys or local Ollama daemon installed (`LLMProvider("openai"/"anthropic")` report `unconfigured`; `LLMProvider("ollama", allow_fallback=False)` raises `LLMProviderError` cleanly without mocking) |
| **Docker Compose CLI / Native Windows Docker Desktop** | **NOT VERIFIED** | `docker compose` plugin & Windows Docker Desktop missing locally (`docker-compose.yml` YAML parsed cleanly statically, individual containers verified manually) |

---

## 3. Setup Commands & Local Startup Procedures

```powershell
# 1. Virtual environment & local env (git-ignored)
python -m venv .venv --system-site-packages
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
# Copy .env.example -> .env and set a random 32+ char SECRET_KEY

# 2. Apply SQLite migrations (`data/nexusai.db`)
.\.venv\Scripts\python.exe -m alembic upgrade head

# 3. Start Backend (`http://127.0.0.1:8000`, Swagger UI `/docs`)
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000

# 4. Start Frontend (`http://localhost:3000`, proxies `/api` -> `:8000`)
cd frontend
npm run dev
```

*Port Note:* `frontend/vite.config.ts` serves Vite on **port `3000`** (not `5173`) and proxies `/api/*` to **`http://localhost:8000`**.

---

## 4. End-to-End Runtime Disruption Trace (`SUP-001` 45-Day Lead-Time Halt)

Executed end-to-end against live `uvicorn` (`:8000`) + `vite` (`:3000`) + Chrome CDP (`docs/screenshots/local_runtime/`):

1. **Supplier Dependency (`/api/v1/analytics/suppliers`):** `HHI = 2300.4` (`MODERATE`), single-source spend `69.19%`, top critical supplier **`Pacific Silicon Foundry`** (`SUP-001`, Taiwan, 45d lead time, `$42.50M` spend).
2. **Operational & Component Bottleneck (`/api/v1/analytics/operational`):** Minimum Days of Supply `16.0d` (`PART-THM-99` bottleneck, `19.0d` gap); `PART-MCU-88` (sourced from `SUP-001`) carries `30.0d` buffer -> **15.0 days** net downtime under a 45-day halt.
3. **Financial Exposure (`/api/v1/analytics/financial`):** `2024-Q4` baseline Current Ratio **`2.6875x`**, Altman Z-Score **`2.36` (`GREY`)**, Composite Risk **`30.0` (`MEDIUM`)**.
4. **Scenario Comparison (`/api/v1/scenarios/compare`):** Comparing unmitigated 45d halt (`-$18,750,000.00` revenue delta, Current Ratio drops to `2.43x`) vs. 20%-premium / 32d-delay alternate qualification (`-$18,750,000.00`, Current Ratio `2.42x`).
5. **RAG Document Upload & Search (`/api/v1/documents/upload`, `/api/v1/retrieval/search`):** Ingested `supplier_risk_memo.txt` (`4` chunks, SHA-256 verified), returned `3` ranked citations.
6. **Knowledge Graph Propagation (`/api/v1/graph/trace/SUP-001`):** Traced `2` causal multi-hop paths across `14` reachable downstream nodes.
7. **Multi-Agent Investigation & Cold-Restart Report (`/api/v1/investigations/{id}/run` & `GET /results`):** Completed (`9` evidence references, `3` prioritized recommendations, verified executive summary); re-tested in Chrome across a full backend process restart ([05_reports.png](screenshots/local_runtime/05_reports.png)).

Screenshots saved in `docs/screenshots/local_runtime/`:
- `01_overview.png`, `02_investigations.png`, `03_knowledge_graph.png`, `04_scenario_lab.png`, `05_reports.png`.

---

## 5. Issues Discovered & Fixed During Live Validation

1. **Cold-Restart `final_report` Omission (`backend/app/api/v1/investigations.py`):**
   - *Symptom:* After restarting Uvicorn against SQLite (`RUNNING_INVESTIGATIONS` in-memory buffer cleared), `ReportsPage` showed `"Report Not Yet Synthesized"` because `/results` omitted `final_report` when falling back to DB rows.
   - *Fix:* Reconstructed `final_report` directly from persisted `Investigation`, `AgentTask`, `EvidenceItem`, `Recommendation`, and `SimulationRun` tables, and added a cold-restart regression check in `backend/tests/test_phase9_release.py`.
2. **PostgreSQL Strict `VARCHAR(50)` Truncation (`backend/app/models/investigation.py`, Migration `002_widen_evidence_page_or_row.py`):**
   - *Symptom:* SQLite silently allowed 54-character evidence reference strings (`'Part Bottleneck: Vapor Chamber Heat Sink (PART-THM-99)'`), whereas live PostgreSQL 16 raised `psycopg2.errors.StringDataRightTruncation: value too long for type character varying(50)`.
   - *Fix:* Widened `EvidenceItem.page_or_row` to `String(255)` via Alembic revision `002_widen_page_or_row` and bounded persistence slices safely in `investigations.py`.
3. **Missing PostgreSQL Driver (`backend/requirements.txt`):**
   - Added `psycopg2-binary>=2.9.9` (`2.8 MB` wheel) cleanly so PostgreSQL Compose/production profiles build and run out of the box while keeping SQLite default intact.

---

## 6. Measured Startup, API Latency & Resource Utilization

Measured on Windows Python 3.13.5 + Node v24.20.0 (Demo Mode, local SQLite):
- **Startup Time:** Backend Uvicorn ready in **`7,368.2 ms` (~7.4s)**; Vite dev server ready in **`2,947.2 ms` (~2.9s)**.
- **Working-Set Memory & CPU:** Python backend processes **`133.81 MB`** working set (`6.91s` CPU); Node/Vite processes **`165.14 MB`** working set (`5.48s` CPU). Total footprint ~`299 MB` RAM — comfortable inside the `7.68 GB` hardware limit.
- **Measured Endpoint Latencies (Live HTTP `127.0.0.1:8000`):**
  - `GET /api/v1/health`: `15.26 ms` (warm repeated p50: `3.90 ms`, max: `5.92 ms`) | `GET /api/v1/health/ready`: `3.71 ms` | `GET /docs`: `1.87 ms`
  - `POST /api/v1/auth/register` (Argon2id): `147.62 ms` | `POST /api/v1/auth/login`: `99.75 ms`
  - `POST /api/v1/analytics/financial`: `29.85 ms` | `suppliers`: `12.59 ms` | `operational`: `15.00 ms`
  - `GET /api/v1/graph/topology`: `91.43 ms` | `GET /api/v1/graph/trace/SUP-001`: `17.06 ms`
  - `POST /api/v1/scenarios/compare`: `17.54 ms` | `POST /api/v1/documents/upload`: `29.20 ms` | `POST /api/v1/retrieval/search`: `13.01 ms`
  - `POST /api/v1/investigations/{id}/run` (full Demo-Mode multi-agent workflow + SQLite commit): `135.52 ms`
  - `POST /api/v1/evaluation/run` (`Config A` vs `Config D`): `820.99 ms`
- **Post-Validation Automated Regression Suites:**
  - Backend Pytest (`.venv`): **61 / 61 passed** (`32.17s`, `0` failed, `0` skipped)
  - Frontend Vitest (`npm test -- --run`): **11 / 11 passed** (`42.40s`, `0` failed, `0` skipped)

---

## 7. Instructions for Optional Host Upgrades (Docker Desktop, Native PostgreSQL, Live LLMs / Ollama)

1. **Docker Desktop & Compose Plugin:**
   - Install **Docker Desktop for Windows** (requires WSL2 backend & admin elevation) OR install `docker-compose-plugin` inside WSL `Ubuntu` (`sudo apt-get update && sudo apt-get install -y docker-compose-v2`). Once installed, run `docker compose up --build -d` (or add `--profile postgres`). Note: reserve at least ~4 GB free disk space on `C:\`.
2. **Native Windows PostgreSQL (Optional Alternative to WSL Container):**
   - Install PostgreSQL 16 via `winget install PostgreSQL.PostgreSQL.16` (prompts for UAC & superuser password), create database `nexusai`, set `DATABASE_URL="postgresql+psycopg2://postgres:<password>@localhost:5432/nexusai"` in `.env`, and run `.\.venv\Scripts\python.exe -m alembic upgrade head`.
3. **Live LLM Providers / Small Local Ollama Model (Fits 7.68 GB RAM):**
   - **Option A — Cloud API (Zero local RAM/disk):** Set `NEXUS_DEMO_MODE=false`, `DEFAULT_LLM_PROVIDER="openai"` (or `"anthropic"`), `ALLOW_LIVE_FALLBACK_TO_DEMO=false`, and supply `OPENAI_API_KEY` or `ANTHROPIC_API_KEY` in `.env` (never commit `.env`).
   - **Option B — Lightweight Local Ollama (~1.3 GB–2.0 GB download; suitable for 7.68 GB RAM):** Install Ollama for Windows (`https://ollama.com/download`), verify free disk > 5 GB, then pull a compact model such as `ollama pull qwen2.5:1.5b` or `ollama pull llama3.2:1b` (`~1.0–1.3 GB` VRAM/RAM), set `DEFAULT_LLM_PROVIDER="ollama"` and `NEXUS_DEMO_MODE=false` in `.env`, and inspect `GET /api/v1/health`. *(Avoid 7B/8B models on this 7.68 GB RAM machine as OS overhead leaves <3 GB free.)*
