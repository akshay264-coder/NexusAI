# Known Limitations & Unexecuted Infrastructure (`docs/KNOWN_LIMITATIONS.md`)

In accordance with engineering transparency, **NexusAI** explicitly documents all scope boundaries, synthetic fixtures, and unexecuted external runtime environments as of `v1.0.0`.

---

## 1. Infrastructure & Runtime Boundaries

| Area | Current Verified State | Limitation & Exact Prerequisites |
|---|---|---|
| **Docker & Compose Runtime** | `docker-compose.yml`, `backend/Dockerfile` (full wheelhouse build without `--no-deps`), `frontend/Dockerfile`, `frontend/nginx.conf` authored & YAML-validated (`db`, `backend`, `frontend`, optional `ollama` profile) | **NOT EXECUTED** locally because Docker CLI/daemon is absent on this host. Verify via `docker compose config && docker compose up --build -d`. |
| **PostgreSQL 16 Integration** | `docker-compose.yml`, Alembic migrations (`001`–`005`), and `psycopg2-binary>=2.9.9` pinned in `backend/requirements.txt` | **NOT EXECUTED** against a live PostgreSQL instance (`psql` / Postgres server unavailable locally); SQLite remains the verified local runtime. |
| **Vercel + Render Free-Tier Hosting** | `frontend/vercel.json` (`/api/:path*` proxy rewrite placeholder before SPA fallback) + `render.yaml` (`--workers 1`, `CORS_ORIGINS` `sync: false`, Demo Mode defaults) | Live deployment not yet executed from this workspace. Replace `https://nexusai-backend.onrender.com` in `frontend/vercel.json` with your live Render URL. Render free-tier web services sleep after ~15 min idle (~30–60s cold start, handled by the frontend wake-up banner) and free-tier SQLite storage is ephemeral across restarts unless backed by a persistent disk or PostgreSQL. |
| **Live External LLM Providers** | Unified router (`demo` \| `ollama` \| `cloud`: Gemini, OpenAI, Groq, Anthropic) with timeouts, retries, fail-closed `ALLOW_LIVE_FALLBACK_TO_DEMO=false`, and health checks | **NOT EXECUTED** against live OpenAI, Anthropic, Gemini, Groq, or local Ollama daemons in this host environment. All verified investigations and benchmarks executed under `NEXUS_DEMO_MODE=true`. |
| **External Databases (Qdrant / Neo4j)** | Optional adapter settings supported cleanly | Defaults use in-process local hybrid vector retrieval and JSON-backed NetworkX graph persistence; live Qdrant/Neo4j clusters were not provisioned locally. |

---

## 2. Analytical & Data Boundaries

- **Synthetic Enterprise Corpus:** Preloaded financial statements, suppliers, inventory SKUs, scenarios, and benchmark datasets represent reproducible **synthetic enterprise fixtures** (*Apex Global Technologies*) — never real audited corporate filings.
- **Modeled Stockout & Stress Estimates:** Operational 30-day stockout figures and Scenario Lab financial deltas represent deterministic conditional stress calculations under stated daily-burn and lead-time assumptions, not empirically calibrated probabilistic forecasts.
- **Curated Archival Connector Snapshots:** `UN Comtrade`, `Open Supply Hub`, and `World Bank Open Data` connectors currently serve clearly labeled **curated archival snapshots** (`is_demo_fallback=True`), not live API feeds. `SEC EDGAR` attempts a live request when `NEXUS_DEMO_MODE=false` (CIK `0001018724`) and otherwise falls back to its curated archival snapshot with matching CIK provenance.
- **Demo Account Access:** `POST /api/v1/auth/demo-login` is enabled strictly when `NEXUS_DEMO_MODE=true` and creates/authenticates a non-privileged `ANALYST` account (`demo@nexusai.local`) with a random server-side Argon2id password; admin routes remain restricted to `ADMIN`.

---

## 3. Evaluation, Scaling & Accessibility Scope

- **Benchmark Execution Environment:** Latency figures (`< 20 ms` / case) reflect deterministic Python + local Demo Mode in-process execution and cannot be extrapolated to network-bound hosted LLM inference calls. External token usage and USD API cost remain `N/A` in Demo Mode.
- **In-Process Rate Limiter & Investigation Cache:** Middleware sliding-window rate limits (`SecurityAndObservabilityMiddleware`) and real-time SSE `RUNNING_INVESTIGATIONS` buffers store state in process memory per worker (`--workers 1`); multi-worker horizontal scaling requires Redis-backed shared state.
- **Optional Neural Embeddings:** `sentence-transformers` is intentionally excluded from `backend/requirements.txt` to keep Render free-tier memory under 512 MB; the retriever uses the lightweight CPU deterministic embedding provider by default.
- **Screen-Reader Audit:** Keyboard navigation (`Tab`, `Ctrl+K`, `Escape`), visible focus outlines, native `<dialog>` semantics, and non-color-only status badges were browser-tested in headless Chrome; dedicated screen-reader software (NVDA / JAWS / VoiceOver) was **not** executed and full screen-reader compliance is not claimed.
