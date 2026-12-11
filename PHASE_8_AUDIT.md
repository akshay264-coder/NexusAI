# PHASE 8 PRODUCTION AUDIT — NexusAI

**Audit Date:** 2026-12-11  
**Branch:** `main` (clean working tree)  
**Latest Verified Commit:** `5951b32` — `feat: implement NexusAI evaluation and benchmarking framework`

---

## 1. Security Gaps Identified
1. **No Authentication or Authorization:** All REST endpoints (`/investigations`, `/documents`, `/graph`, `/scenarios`, `/evaluation`) are unauthenticated. No user accounts, Argon2id password hashing, JWT access/refresh tokens, token revocation, or RBAC (`ADMIN`, `ANALYST`, `VIEWER`) exist.
2. **Permissive CORS & Missing API Guards:** `backend/app/main.py` sets `allow_origins=["*"]` with `allow_credentials=True` and has no rate limiting, request-size limit middleware, or HTTP security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
3. **Document Upload Hardening:** `backend/app/rag/ingestion.py` checks extensions and 25MB size limits, but lacks PDF magic-byte (`%PDF-`) validation, path-traversal filename sanitization, and UUID-based safe internal storage filenames.

---

## 2. Database & Persistence Gaps
1. **Ephemeral Document Metadata:** `backend/app/api/v1/documents.py` stores `DOCUMENT_STORE` in a Python dict (`dict[str, DocumentMetadata]`), causing document registry loss on server restart.
2. **No Versioned Migrations or Indexes:** Database uses `Base.metadata.create_all(bind=engine)` without Alembic migrations or explicit indexes on foreign keys / status columns.

---

## 3. Background Job Reliability Gaps
- `RUNNING_INVESTIGATIONS` in `investigations.py` is in-memory only. No unified `BackgroundJob` persistence table exists tracking `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`, duplicate-job keys, retries, or timestamps across investigations, evaluations, and connector syncs.

---

## 4. LLM Provider & Observability Gaps
- `LLMProvider` (`backend/app/core/llm_provider.py`) silently falls back to `_generate_demo_response()` on failure, lacks bounded exponential backoff retries, `429` handling, opt-in live vs. demo distinction, provider health reachability checks, and transparent token pricing.
- No structured JSON logging, request correlation IDs (`X-Request-ID`), or per-request latency headers exist; `/api/v1/health` marks `llm_engine` healthy without checking external provider reachability when non-demo is configured.

---

## 5. Performance & Deployment Gaps
- **Frontend Bundle Bloat:** Phase 7 build produced `790.03 kB` single JS chunk because all 11 workspaces (including React Flow & Recharts) load eagerly in `App.tsx`. No `React.lazy`, `<Suspense>`, or `ErrorBoundary` exists.
- **No Containerization:** No `Dockerfile`, `docker-compose.yml`, backup/restore scripts, or `DEPLOYMENT_GUIDE.md` exist yet.
- **Existing Reusable Assets:** SQLAlchemy session factory (`database.py`), Pydantic `Settings` (`config.py`), `argon2-cffi` (installed), `PyJWT` & `alembic` (installed in Stage 1), and JSON graph storage (`JsonGraphStorageBackend`).
