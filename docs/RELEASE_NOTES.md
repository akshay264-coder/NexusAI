# NexusAI Release Notes (`v1.0.0`)

**Release Tag Candidate:** `v1.0.0-portfolio`
**Release Audit Reference:** [docs/FINAL_RELEASE_AUDIT.md](FINAL_RELEASE_AUDIT.md)

---

## Highlights Included in `v1.0.0`

### Multi-Agent & Deterministic Intelligence (Phases 1–5)
- **Deterministic Analytical Engines (`backend/app/analytics/`):** Financial ratios + Altman Z-Score, HHI & single-source supplier analytics, inventory Days-of-Supply & bottleneck modeling, scenario simulation (`demand_fluctuation_pct`, price surge, freight shock, alternate supplier mitigation), and cycle-safe graph propagation.
- **LangGraph Orchestration (`backend/app/agents/`, `backend/app/orchestration/`):** Stateful `Supervisor` coordinating `Financial`, `Supplier`, `Operational`, `Scenario`, `Critic` (evidence & calculation verification + bounded retries), and `Report` synthesis with SSE streaming.
- **RAG & Document Intelligence (`backend/app/rag/`, `backend/app/connectors/`):** Validated `.pdf`/`.csv`/`.json`/`.txt`/`.md` ingestion with table preservation, dense + lexical hybrid retrieval, and modular connector status disclosure (live vs. archival fallback).
- **Dynamic Knowledge Graph (`backend/app/graph/`):** Typed `GraphNode`/`GraphEdge` Pydantic schemas, conservative entity resolution with duplicate/collision diagnostics, evidence provenance tracking, and versioned JSON graph persistence.

### Enterprise Frontend & UI/UX Transformation (Phase 6 & UI/UX Refresh)
- **11 Lazy-Loaded Workspaces (`frontend/src/pages/`):** Overview, Investigations, Financial Intelligence, Supplier Intelligence, Operational Intelligence, Knowledge Graph Explorer (`Overview`/`Focus`/`Trace` modes via React Flow), Scenario Lab (5-step simulation & comparison), Reports (search/sort/JSON export), Data Sources (drag-and-drop upload + hybrid search), Evaluation & Benchmarks, and Settings.
- **Dual-Theme Design System:** Enterprise Light default (`#F4F6F9` / `#FFFFFF` / `#17243A`) + persistent Dark theme (`#0B1220` / `#111827`), `Inter` typography with `tabular-nums`, `Ctrl+K` Quick Jump Command Palette, accessible native `<dialog>` modals, non-color-only `StatusBadge` severity icons, and reduced-motion support.

### Evaluation, Security Hardening & Final Release Audit Fixes (Phases 7–9 + Final Audit)
- **Evaluation Suite (`backend/app/evaluation/`):** 33-case `nexus_benchmark_v1`, 4 isolated architectures (`Config A`–`Config D`), 9 scenario stress tests, 3 ablation studies, and persisted experiment history.
- **Production Security (`backend/app/security/`):** Argon2id hashing, 30m access + 7d refresh rotation, `revoked_tokens` DB JTI revocation, bootstrap first-user `ADMIN` + mass-assignment `403` guard, server-side `ADMIN`/`ANALYST`/`VIEWER` RBAC, upload magic-byte & path-traversal validation, sliding-window rate limit (`429`), 26 MB payload guard (`413`), security headers, and SHA-256 backup/restore (`scripts/backup_restore.py`).
- **Final Release Audit Remediations:**
  - Restricted `POST /api/v1/evaluation/compare-configs` (`ADMIN`/`ANALYST`) and `GET /api/v1/evaluation/compare-experiments` (`ADMIN`/`ANALYST`/`VIEWER`).
  - Added automatic SQLite parent-directory creation (`backend/app/core/database.py`), `/health/live` rate-limit exemption (`backend/app/security/middleware.py`), production placeholder `SECRET_KEY` startup warning (`backend/app/main.py`), Nginx asset `X-Content-Type-Options` inheritance (`frontend/nginx.conf`), and concise Evaluation chart X-axis labels (`EvaluationPage.tsx`).
