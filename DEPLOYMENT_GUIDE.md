# NexusAI Deployment & Operations Guide

This guide covers local development, Docker Compose deployment, database migrations, authentication configuration, health probes, backup/restore, and troubleshooting for **NexusAI**.

---

## 1. Prerequisites

- **Local Development:** Python 3.11+ and Node.js 20+
- **Containerized Deployment:** Docker Engine 24+ and Docker Compose v2
- **External API Keys (Optional):** Required only if switching `DEFAULT_LLM_PROVIDER` away from `demo` (`openai`, `anthropic`, or a reachable `ollama` host).

---

## 2. Environment Configuration

1. Copy the template:
   ```bash
   cp .env.example .env
   ```
2. Generate a strong `SECRET_KEY` (32+ characters) before running Compose or staging/production environments:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
3. Configure security & provider options in `.env`:
   - `ENVIRONMENT`: `development` or `production`
   - `ACCESS_TOKEN_EXPIRE_MINUTES`: Short-lived JWT lifetime (default `30`)
   - `REFRESH_TOKEN_EXPIRE_DAYS`: Refresh JWT lifetime (default `7`)
   - `COOKIE_SECURE`: Set `true` behind HTTPS/TLS reverse proxies
   - `CORS_ORIGINS`: Comma-separated list of allowed frontend origins (e.g. `https://nexusai.vercel.app,http://localhost:3000`); falls back to `ALLOWED_ORIGINS` JSON array if unset
   - `RATE_LIMIT_REQUESTS_PER_MINUTE`: Sliding-window API rate limit per client IP (default `240`)
   - `DEFAULT_LLM_PROVIDER`: `demo` | `openai` | `anthropic` | `ollama`
   - `ALLOW_LIVE_FALLBACK_TO_DEMO`: Keep `false` in production so external LLM failures surface explicitly rather than silently substituting demo output.

---

## 3. Local Development Setup

### Backend
```bash
pip install -r backend/requirements.txt
alembic upgrade head
uvicorn backend.app.main:app --reload --port 8000
```

### Frontend
```bash
cd frontend
npm ci
npm run dev
```

Vite serves the frontend on `http://localhost:3000` and proxies `/api/*` requests to `http://localhost:8000`.

---

## 4. Docker Compose Deployment

The repository ships a multi-stage production-oriented setup:
- `backend/Dockerfile`: Python 3.11-slim non-root (`nexus`) image running `alembic upgrade head` on startup followed by Uvicorn on port `8000`.
- `frontend/Dockerfile`: Multi-stage Node 20 build served by unprivileged `nginx:1.27-alpine` on port `8080`, using `frontend/nginx.conf` to reverse-proxy `/api/` (with `proxy_buffering off;` for Server-Sent Events).
- `docker-compose.yml`: Connects `backend` and `frontend` on `nexusai-internal`, persists database/uploads/graph files on named volumes (`nexusai_data`, `nexusai_backups`), and includes an opt-in `postgres` profile.

### Start with Persistent SQLite Volume
```bash
docker compose up -d --build
```
Access the UI at `http://localhost:8080` and API health check at `http://localhost:8000/api/v1/health/ready`.

### Start with PostgreSQL Profile
1. Add `POSTGRES_PASSWORD=<strong-password>` and `DATABASE_URL=postgresql+psycopg2://nexus:<strong-password>@postgres:5432/nexusai` to `.env` (`psycopg2-binary>=2.9.9` is already included in `backend/requirements.txt`).
2. Run:
```bash
docker compose --profile postgres up -d --build
```

---

## 4b. Vercel (Frontend) + Render (Backend) Deployment

1. **Deploy Backend on Render (`render.yaml`):**
   - Connect the repository as a Render Blueprint or Web Service using `render.yaml`.
   - Render runs `alembic upgrade head` and `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --workers 1` (`--workers 1` preserves in-process rate limiting, SSE buffers, retriever, and graph state).
   - Set `CORS_ORIGINS` in the Render dashboard to your deployed Vercel origin (e.g., `https://your-app.vercel.app`).
   - Note: Render free-tier web services spin down after ~15 min idle (~30–60s cold start; the frontend automatically displays a non-blocking wake-up banner and retries `/api/v1/health`). SQLite on the free tier is ephemeral across restarts — attach a persistent disk or PostgreSQL for durable state.
2. **Configure Same-Origin Proxy on Vercel (`frontend/vercel.json`):**
   - Replace `https://nexusai-backend.onrender.com` in `frontend/vercel.json`'s `/api/:path*` rewrite (placed **before** the `/(.*)` SPA catch-all) with your live Render backend URL:
     ```json
     {
       "rewrites": [
         {
           "source": "/api/:path*",
           "destination": "https://<your-service>.onrender.com/api/:path*"
         },
         {
           "source": "/(.*)",
           "destination": "/index.html"
         }
       ]
     }
     ```
   - Keeping API traffic on the same Vercel origin ensures `samesite="lax"` `HttpOnly` cookies **and** `EventSource` SSE streams (`/api/v1/investigations/{id}/stream`) work seamlessly without cross-site cookie blocks.
   - *(Optional direct-origin setup)*: If you prefer calling the backend directly without the Vercel rewrite, set `VITE_API_BASE_URL=https://<your-service>.onrender.com` in Vercel and set `CORS_ORIGINS` on Render to your exact Vercel domain. Standard `fetch` requests will authenticate via `Authorization: Bearer`, though `EventSource` SSE streaming still prefers the same-origin rewrite.
3. **One-Click Demo Access:**
   - When `NEXUS_DEMO_MODE=true`, `POST /api/v1/auth/demo-login` lets visitors sign in via **Use Demo Account (Analyst)** in the Sign In modal as a non-admin `ANALYST` (`demo@nexusai.local`) with a random server-generated Argon2id password (no secrets bundled in frontend code). Admin governance routes remain protected.

---

## 5. Authentication & First-Time User Bootstrap

1. When the `users` table is empty, the **first registered user** via `POST /api/v1/auth/register` (or the **Sign In / Register** modal in the header) is granted the `ADMIN` role automatically.
2. Subsequent registrations can request `ANALYST` or `VIEWER`; attempting to self-register as `ADMIN` returns HTTP `403`.
3. Only `ADMIN` users may change roles via `PATCH /api/v1/auth/users/{user_id}/role` or access restricted operations such as document deletion and graph rebuilds.

---

## 6. Database Persistence & Migrations

- **SQLite / PostgreSQL (SQLAlchemy + Alembic):** Stores users, revoked JWT JTIs, investigations, document metadata, background job state, and evaluation experiment runs (`evaluation_experiments`).
- **Local Filesystem (`data/`):** Stores UUID-named uploaded raw files (`data/uploads/`) and persisted knowledge graph JSON (`data/knowledge_graph.json`).
- **Alembic Commands:**
  ```bash
  alembic current
  alembic upgrade head
  ```

---

## 7. Health Checks & Observability

- **Liveness:** `GET /api/v1/health/live` -> Confirms API process responsiveness.
- **Readiness / Dependencies:** `GET /api/v1/health` and `GET /api/v1/health/ready` -> Checks SQLite/DB query execution, Knowledge Graph engine node/edge load, Vector Retrieval availability, Background Job manager, and LLM Provider configuration/reachability (never claims an unconfigured external provider is live).
- **Structured Logs & Request Tracing:** Every HTTP response includes `X-Request-ID` and `X-Process-Time-Ms` headers, and backend stdout emits structured JSON logs with redacted credentials.

---

## 8. Backup & Recovery

NexusAI includes `scripts/backup_restore.py`, which performs an online SQLite backup, exports experiment rows to JSON, copies `data/knowledge_graph.json` and `data/uploads/`, writes a SHA-256 `manifest.json`, and creates a compressed archive.

### Create a Backup
```bash
python scripts/backup_restore.py backup --backup-dir backups --db nexusai.db --graph data/knowledge_graph.json --uploads data/uploads
```

### Restore from Backup
```bash
python scripts/backup_restore.py restore backups/nexusai_backup_<timestamp>.tar.gz --db nexusai.db --graph data/knowledge_graph.json --uploads data/uploads
```
Checksums are verified automatically against `manifest.json` before overwriting destination paths.

---

## 9. Troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| HTTP `401 Invalid or expired token` | Access token expired or revoked on logout | Call `/api/v1/auth/refresh` (handled automatically in the frontend client) or sign in again |
| HTTP `403 Insufficient role permissions` | User holds `VIEWER` or `ANALYST` role on privileged endpoint | Authenticate as `ADMIN` or promote role via `ADMIN` |
| HTTP `413 Payload Too Large` | Request exceeds `MAX_REQUEST_SIZE_BYTES` (26 MB) | Split large datasets or adjust limit cleanly |
| `502 / LLMProviderError` in live mode | External API key missing, timeout, or upstream 429 | Verify `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / Ollama reachability or switch `DEFAULT_LLM_PROVIDER=demo` |
| Docker Compose fails on startup | `SECRET_KEY` unset in `.env` | Copy `.env.example` to `.env` and populate `SECRET_KEY` |
