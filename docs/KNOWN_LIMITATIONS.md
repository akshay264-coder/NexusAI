# Known Limitations & Unexecuted Infrastructure (`docs/KNOWN_LIMITATIONS.md`)

In accordance with engineering transparency, **NexusAI** explicitly documents all scope boundaries, synthetic fixtures, and unexecuted external runtime environments as of `v1.0.0`.

---

## 1. Infrastructure & Runtime Boundaries (Local Windows Host)

| Area | Current Verified State | Limitation & Exact Prerequisites |
|---|---|---|
| **Docker & Compose Runtime** | `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf` authored & YAML-validated (`backend`, `frontend`, `postgres`) | **NOT EXECUTED** locally because Docker CLI/daemon is absent on this host. Verify via `docker compose config && docker compose up --build -d`. |
| **PostgreSQL 16 Integration** | `docker-compose.yml --profile postgres`, Alembic `001_baseline.py` migration script | **NOT EXECUTED** against a live PostgreSQL instance (`psql` / Postgres server unavailable locally); additionally, `psycopg2-binary` is not pinned in minimal `backend/requirements.txt` and must be installed alongside PostgreSQL usage. |
| **Live External LLM Providers** | Hardened adapters exist (`backend/app/core/llm_provider.py`) with timeouts, retries, fail-closed `ALLOW_LIVE_FALLBACK_TO_DEMO=false`, and health checks | **NOT EXECUTED** against live OpenAI, Anthropic, or local Ollama daemons (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, and `ollama` unavailable locally). All verified investigations and benchmarks executed under `NEXUS_DEMO_MODE=true`. |
| **External Databases (Qdrant / Neo4j)** | Optional adapter settings supported cleanly | Defaults use in-process local hybrid vector retrieval and JSON-backed NetworkX graph persistence; live Qdrant/Neo4j clusters were not provisioned locally. |

---

## 2. Analytical & Data Boundaries

- **Synthetic Enterprise Corpus:** Preloaded financial statements, suppliers, inventory SKUs, scenarios, and benchmark datasets represent reproducible **synthetic enterprise fixtures** (*Apex Global Technologies*) — never real audited corporate filings.
- **Modeled Stockout & Stress Estimates:** Operational 30-day stockout figures and Scenario Lab financial deltas represent deterministic conditional stress calculations under stated daily-burn and lead-time assumptions, not empirically calibrated probabilistic forecasts.
- **Connector Offline Provenance:** When external SEC EDGAR, UN Comtrade, Open Supply Hub, or World Bank endpoints are unreachable or unauthenticated, connectors explicitly surface archival/demo fallback provenance rather than fabricating live feeds.

---

## 3. Evaluation, Scaling & Accessibility Scope

- **Benchmark Execution Environment:** Latency figures (`< 20 ms` / case) reflect deterministic Python + local Demo Mode in-process execution and cannot be extrapolated to network-bound hosted LLM inference calls. External token usage and USD API cost remain `N/A` in Demo Mode.
- **In-Process Rate Limiter & Investigation Cache:** Middleware sliding-window rate limits (`SecurityAndObservabilityMiddleware`) and real-time SSE `RUNNING_INVESTIGATIONS` buffers store state in process memory per worker (`--workers 1`); multi-worker horizontal scaling requires Redis-backed shared state.
- **Screen-Reader Audit:** Keyboard navigation (`Tab`, `Ctrl+K`, `Escape`), visible focus outlines, native `<dialog>` semantics, and non-color-only status badges were browser-tested in headless Chrome; dedicated screen-reader software (NVDA / JAWS / VoiceOver) was **not** executed and full screen-reader compliance is not claimed.
