# NexusAI — Multi-Agent Financial & Supply Chain Risk Intelligence

> **Connecting Financial Intelligence with Supply Chain Decisions.**

[![CI](https://github.com/akshay264-coder/NexusAI/actions/workflows/ci.yml/badge.svg)](https://github.com/akshay264-coder/NexusAI/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6.svg)](https://www.typescriptlang.org/)

**NexusAI** is a 100% free, open-source **Multi-Agent Financial & Supply Chain Risk Intelligence Platform** built with **FastAPI**, **LangGraph**, **NetworkX**, **SQLAlchemy + Alembic**, and **React + TypeScript + Tailwind CSS**.

All bundled enterprise figures (*Apex Global Technologies*), suppliers, inventory records, and benchmark cases are clearly labeled **synthetic demonstration data** for reproducible local execution with zero paid APIs or GPUs required.

---

## Verified Results

Measured on `nexus_benchmark_v1` (33 synthetic cases, `top_k = 3`, **Demo / Deterministic Mode**, `NEXUS_DEMO_MODE=true`) — see [docs/BENCHMARK_RESULTS.md](docs/BENCHMARK_RESULTS.md) for all 7 domain scorers and reproduction command:

| Metric | Verified Result | Notes |
|---|---|---|
| **Config D (Graph + Multi-Agent RAG) Overall** | **0.9668** (33/33 cases, 100%) | vs. Config A `0.4800`, Config B `0.3586`, Config C `0.8506` |
| **Numerical & Classification Accuracy (Config D)** | **1.0000 / 1.0000** | Tolerance-checked deterministic math preserved |
| **Graph Path Recall / Precision (Config D)** | **1.0000 / 0.7429** | Multi-hop `CROSS_DOMAIN` supply → finance traversal |
| **Retrieval (`P@3 / R@3 / MRR / NDCG`)** | **1.0000 / 1.0000 / 1.0000 / 1.0000** | Controlled fixture corpus (Configs B, C, D) |
| **Latency — Config D (Median / p95)** | **19.71 ms / 25.98 ms** | In-process deterministic mode (hosted LLM cost/tokens: `N/A`) |
| **Automated Test Suites** | **76 backend `pytest` · 27 frontend Vitest** | **103 total**; `tsc && vite build` green; CI via `.github/workflows/ci.yml` |

---

## Core Intelligence Loop

```text
Live CSV / JSON / PDF Upload (Preview -> Column Mapping -> Ingest)
        │
        ▼
SQL Records + Hybrid Vector Index + Live Knowledge Graph Sync
        │
        ▼
7-Agent LangGraph Workflow  +  Token-by-Token SSE Synthesis ([1], [2] Inline Citations)
        │
        ▼
Clickable Source Context Drawer  ──▶  Human Feedback (Up/Down, Reason Tags, Comments)
        │                                          │
        ▼                                          ▼
Scenario Snapshots & Normalized Compare     Live Evaluation Quality Summary
        │
        ▼
Exportable Briefs (PDF / Markdown / Formula-Safe CSV)
        │
        ▼
Enterprise Governance (ADMIN RBAC, Immutable Audit Logs, Hot SQLite Backup)
```

---

## Architecture & Release Matrix

| Layer | Implementation | Notes |
|---|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, React Flow | **11 lazy workspaces**, neutral zinc Light/Dark theme, `Ctrl+K` Command Palette |
| **Backend API** | FastAPI, Pydantic v2, Uvicorn, `fpdf2`, `pypdf`, `python-multipart` | Structured `/api/v1/health` (`db_ok`, `alembic_revision`, `llm_mode`, `demo_ready`) |
| **LLM Runtime** | Unified router (`demo` \| `ollama` \| `cloud`) + SSE `/llm/stream` | Live mode switcher in Header/Settings; Gemini & Groq free tiers + local Ollama |
| **Multi-Agent & Graph** | LangGraph 7-agent orchestration + NetworkX Knowledge Graph | Entity resolution, multi-hop propagation, provenance tags |
| **Database & Migrations** | SQLAlchemy + Alembic (**`001` → `005_admin_governance_audit`**) | SQLite zero-config default + PostgreSQL 16 compatible |
| **Security & Governance** | Argon2id, PyJWT rotation/revocation, RBAC (`ADMIN`/`ANALYST`/`VIEWER`) | Audit logs, formula-safe CSV exports, hot `sqlite3.Connection.backup()` |
| **Automated Tests & CI** | **76 backend `pytest`** + **27 frontend Vitest** + `tsc && vite build` | Automated via `.github/workflows/ci.yml` on `push`/`pull_request` |

---

## 5-Minute Local Quickstart

### Windows (PowerShell)
```powershell
# Terminal 1 — Backend (:8000)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend (:3000)
cd frontend
npm ci
npm run dev
```

### macOS / Linux
```bash
# Terminal 1 — Backend (:8000)
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
alembic upgrade head
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 — Frontend (:3000)
cd frontend && npm ci && npm run dev
```

Open **`http://localhost:3000`**, click **Sign In** to register the first **ADMIN** account, and explore all 11 workspaces in Demo Mode immediately. Interactive OpenAPI docs live at **`http://localhost:8000/docs`**.

### Free LLM Configuration (Optional)
Copy `.env.example` to `.env` (never commit `.env`):
- **Demo Mode (default):** `LLM_MODE="demo"` — zero keys, offline, deterministic grounded streaming.
- **Local Ollama:** install from [ollama.com](https://ollama.com), run `ollama pull qwen2.5:1.5b`, set `LLM_MODE="ollama"`.
- **Google Gemini Free Tier:** get a key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey), set `LLM_MODE="cloud"`, `CLOUD_PROVIDER="gemini"`, `GEMINI_API_KEY`.
- **Groq Free Tier:** get a key at [console.groq.com/keys](https://console.groq.com/keys), set `LLM_MODE="cloud"`, `CLOUD_PROVIDER="groq"`, `GROQ_API_KEY`.

### Docker Compose (PostgreSQL 16 + Optional Ollama)
```bash
docker compose up --build -d
# With optional local Ollama container:
docker compose --profile local-llm up --build -d
```

---

## 1-Click Free Cloud Deployment (Render + Vercel)

1. **Backend on Render (Free Web Service):**
   - Connect `akshay264-coder/NexusAI` in [render.com](https://render.com) — Render automatically detects [render.yaml](render.yaml).
   - Starts in **Demo Mode** with SQLite, runs `alembic upgrade head`, generates `SECRET_KEY`, and probes `/api/v1/health`.
   - Note: Render free tier uses ephemeral disk; use **Settings → Backup & Data → Download SQLite Backup** or connect a free external Postgres URL (`DATABASE_URL`).
2. **Frontend on Vercel (Free Hobby):**
   - Import the repo in [vercel.com](https://vercel.com) with **Root Directory** = `frontend` ([frontend/vercel.json](frontend/vercel.json) handles SPA routing).
   - Proxy `/api/*` or set your backend origin, then add the deployed Vercel URL to `CORS_ORIGINS` on Render (comma-separated).

---

## Key API Endpoint Groups (`/api/v1`)

- **Health:** `GET /health` (`status`, `db_ok`, `alembic_revision`, `llm_mode`, `demo_ready`), `/health/live`, `/health/ready`
- **Auth & RBAC:** `/auth/bootstrap-status`, `/register`, `/login`, `/refresh`, `/logout`, `/me`
- **LLM & History:** `GET/POST/PUT /llm/config`, `POST /llm/stream` (SSE + inline citations), `GET/DELETE /llm/runs`
- **Live Data Ingestion:** `POST /data-sources/preview`, `POST /data-sources/ingest`, `GET /data-sources`, `GET /data-sources/{id}/records`, `DELETE /data-sources/{id}`
- **Evidence & Evaluation:** `GET /evidence/{id}/context`, `POST /evaluation/feedback`, `GET /evaluation/summary`, `/evaluation/run`, `/evaluation/experiments`
- **Graph, Scenarios & Reports:** `/graph/*`, `/scenarios/run`, `/scenarios/snapshots`, `/scenarios/compare`, `POST /reports/export` (`pdf` | `md` | `csv`)
- **Admin Governance (`ADMIN`-only):** `GET/POST /admin/users`, `PATCH /admin/users/{id}`, `POST /admin/users/{id}/reset-password`, `GET /admin/audit-logs`, `GET /admin/audit-logs/export`, `GET /admin/backup/status`, `GET /admin/backup/sqlite`

---

## Verification & Benchmark Integrity

Controlled demo-mode evaluation across **33 synthetic cases** (`nexus_benchmark_v1`; full methodology in [docs/EVALUATION_METHODOLOGY.md](docs/EVALUATION_METHODOLOGY.md)):

| Configuration | Completion | Numerical Acc | Retrieval R@3 | Path Recall | Citation Cov | Contradiction Det | Overall |
|---|---|---|---|---|---|---|---|
| `CONFIG_A_DETERMINISTIC` | 1.00 | 1.0000 | 0.0000 | N/A | 0.0000 | N/A | **0.4800** |
| `CONFIG_B_SINGLE_AGENT_RAG` | 1.00 | 0.0000 | 1.0000 | 0.0000 | 1.0000 | 0.0000 | **0.3586** |
| `CONFIG_C_MULTI_AGENT_RAG` | 1.00 | 0.8214 | 1.0000 | 0.0000 | 1.0000 | 0.5000 | **0.8506** |
| `CONFIG_D_GRAPH_MULTI_AGENT_RAG` | 1.00 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | **0.9668** |

*Synthetic benchmark disclosure: scores above reflect offline deterministic demo-mode execution, not live hosted LLM trials.*

---

## Screenshots

![NexusAI Overview Light](docs/screenshots/ui_ux/overview-light.png)
![NexusAI Investigations](docs/screenshots/ui_ux/investigations.png)
![NexusAI Knowledge Graph](docs/screenshots/ui_ux/knowledge-graph.png)
![NexusAI Scenario Lab](docs/screenshots/ui_ux/scenario-lab.png)

More screenshots are stored under [docs/screenshots/ui_ux/](docs/screenshots/ui_ux/).

---

## License

Released under the [MIT License](LICENSE). See [docs/SECURITY.md](docs/SECURITY.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) for architecture and security notes.
