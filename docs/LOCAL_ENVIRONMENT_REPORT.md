# NexusAI — Local Environment Inspection Report (`docs/LOCAL_ENVIRONMENT_REPORT.md`)

**Inspection Date:** 2026-12-11
**Host OS:** Windows (with WSL2 `Ubuntu`)

---

## 1. Installed Runtimes & Toolchains

| Component | Detected Status | Exact Version / Path |
|---|---|---|
| **Python** | **Available** | `Python 3.13.5` (`C:\Users\aksha\AppData\Local\Programs\Python\Python313\python.exe`, `pip 25.1.1`) |
| **Node.js & npm** | **Available** | `Node v24.20.0`, `npm 11.19.0` |
| **Git** | **Available** | `git version 2.54.0.windows.1` |
| **WSL2** | **Available** | Distribution: `Ubuntu` (`wsl.exe` at `C:\WINDOWS\system32\wsl.exe`) |
| **Docker (Windows)** | **Not Installed** | `C:/Program Files/Docker` absent |
| **Docker Engine (WSL Ubuntu)** | **Running** | `Docker version 29.1.3` (`Containers: 0`, `Images: 9`; `docker compose` / `docker-compose` plugin **not installed**) |
| **PostgreSQL** | **Not Installed** | Absent on both Windows host and WSL `Ubuntu` (`psycopg2` Python driver also absent) |
| **Ollama** | **Not Installed** | Absent on both Windows host and WSL `Ubuntu` |

---

## 2. Compute, Memory & Disk Resources (Actual Observed Values)

| Resource | Measured Value | Operational Implication |
|---|---|---|
| **Physical RAM** | **7.68 GB total** (`0.80 GB` free during inspection) | Tight RAM budget; avoid heavyweight local 7B/8B LLM weights or simultaneous heavy containers. |
| **CPU** | **8 logical processors** | Adequate for local FastAPI, Vite, SQLite, NetworkX, and lightweight quantized models if needed. |
| **Windows Drive (`C:\`)** | **13.57 GB free** (`237.65 GB` total, ~95% utilized) | Limited headroom; avoid large multi-GB package downloads or unnecessary container bloat. |
| **WSL Root Mount (`/`)** | `952 GB` virtual quota backed by host `C:\` | Effectively capped by the `13.57 GB` free Windows host space. |

---

## 3. Existing Project Dependencies & Configuration

- **Virtual Environments:** Neither `.venv` nor `backend/.venv` existed prior to setup.
- **Python Backend Packages:** `fastapi`, `uvicorn`, `langgraph`, `alembic`, `sqlalchemy`, and `httpx` are already installed in Python 3.13 (`psycopg2` is `False`).
- **Frontend Node Packages:** `frontend/node_modules` already exists (`True`).
- **Configured Local Ports (`frontend/vite.config.ts`):**
  - Backend API: `http://127.0.0.1:8000` (`/docs` OpenAPI UI)
  - Frontend Vite Dev Server: `http://127.0.0.1:3000` (proxies `/api/*` -> `http://localhost:8000`)
- **Environment Variables & `.env`:** `.env` was absent (`False`); `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OLLAMA_BASE_URL`, `DATABASE_URL`, `SECRET_KEY`, and `POSTGRES_PASSWORD` are unset (`False`).

---

## 4. Phase 1 Recommendations Before Execution

1. **Non-Docker Setup First (Zero Extra Downloads):** Create a lightweight `.venv --system-site-packages` (or reuse Python 3.13), generate `.env` from `.env.example` (`NEXUS_DEMO_MODE=true`, SQLite `./data/nexusai.db`), run `alembic upgrade head`, and validate all 11 workspaces on `http://localhost:3000` + `http://localhost:8000`.
2. **PostgreSQL Validation Strategy:** Instead of installing a heavy native Windows service or bloating `C:\`, add `psycopg2-binary` (if missing) cleanly and test whether WSL Docker (`docker run` with lightweight `postgres:16-alpine`) can run real PostgreSQL integration + Alembic migrations, OR document exact host installation steps cleanly.
3. **Docker Validation Scope:** Docker Engine `29.1.3` inside WSL `Ubuntu` allows testing `docker build` and `docker run` container networking directly, while noting that Docker Desktop for Windows and the `docker compose` plugin are absent.
4. **LLM Validation:** Ollama is not installed and no hosted API keys exist locally; avoid downloading multi-GB weights automatically onto a 7.68 GB RAM / 13.57 GB disk laptop without explicit user confirmation, while validating provider health checks and fail-closed error paths locally.
