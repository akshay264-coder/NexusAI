# NexusAI — Technical Project Walkthrough & Interview Defense

## 1. Business & Technical Problem
Enterprises analyze balance-sheet health and procurement telemetry in disconnected silos. Yet a disruption at one Tier-1 single-source supplier triggers inventory stockouts, assembly halts, revenue loss, working-capital compression, and liquidity covenant pressure. Technically, naive single-agent LLM chatbots fail on these investigations in three ways:
1. They hallucinate arithmetic across financial statements and safety-stock formulas.
2. Unstructured vector RAG misses multi-hop structural dependencies (`Supplier -> Component -> BOM -> Revenue`).
3. Single-pass synthesis rarely checks contradictions or missing inputs before generating executive prose.

---

## 2. Core Architectural Choices & Why

- **Why Multi-Agent LangGraph vs. Single Prompt:** Decomposing financial, supplier, operational, and scenario workflows isolates prompts, schemas, and domain tools while enabling parallel specialist execution before a deterministic+LLM **Critic Agent** audits claims and triggers bounded retries (`max_retries = 2`).
- **Why Knowledge Graph + Vector RAG:** Semantic similarity finds *text passages* (`supplier_risk_memo.txt`), while typed **NetworkX** graph traversal deterministically uncovers multi-hop cascading dependencies across entity aliases resolved by `EntityResolver`.
- **Why Deterministic Engines Remain Non-Negotiable:** Ratios (Current, Quick, Altman Z-Score), supplier HHI, inventory DoS/ROP, and disruption revenue deltas are computed in pure Python (`backend/app/analytics/`). LLMs interpret verified numerical outputs and citations; they never invent dollar impacts.
- **Why Fail-Closed Provider Abstraction:** If an operator configures `openai`, `anthropic`, or `ollama` and the endpoint fails with `ALLOW_LIVE_FALLBACK_TO_DEMO=false`, NexusAI raises `LLMProviderError` transparently rather than masking outage with mock prose.

---

## 3. Research & Benchmark Trade-offs
Under controlled demo-mode evaluation (`nexus_benchmark_v1`, 33 synthetic cases):
- Config A (`0.4800`) computes exact isolated formulas (`1.04 ms`) but cannot explain cross-domain cascades or cite evidence.
- Config B (`0.3586`) retrieves text snippets (`1.0000` Recall@3) but scores `0.0000` on deterministic multi-step calculation & contradiction checks in single-pass mode.
- Config D (`0.9668`) pairs specialized deterministic calculation, RAG provenance, Knowledge Graph paths, and Critic auditing for `+13.92 ms` incremental latency over Config A.

*Important Disclosure:* All verified benchmark numbers reflect `NEXUS_DEMO_MODE=true` using clearly labeled synthetic data; live stochastic external LLM evaluation remains unexecuted pending provider API keys.

---

## 4. Technical Interview Q&A

**Q1: How do you prevent an LLM from hallucinating financial exposure numbers in a disruption report?**
*Answer:* Financial ratios, Altman Z-Scores, inventory buffers, and baseline-vs-stressed P&L deltas are computed exclusively in stateless pure-Python deterministic engines (`FinancialIntelligenceEngine`, `OperationalIntelligenceEngine`, `ScenarioSimulationEngine`). Agents pass structured Pydantic results into `InvestigationState`, and the `CriticAgent` rejects mismatched figures and cites deterministic engine formulas alongside RAG chunks.

**Q2: What breaks if two specialist agents retrieve and cite the exact same uploaded RAG document chunk?**
*Answer:* During Phase 9 full user-journey testing, we caught a real SQLite `UNIQUE constraint failed: evidence_items.id` bug where two specialists appended the same raw chunk ID without session flush deduplication. We fixed this in `investigations.py` by deduplicating state lists and hashing `(investigation_id, raw_id)` into a `VARCHAR(36)`-safe primary key (`ev-<32 hex chars>`), preserving cross-investigation citation isolation and strict PostgreSQL column width compatibility.

**Q3: Why keep an in-memory NetworkX + JSON persistence layer instead of requiring Neo4j and Qdrant for local setup?**
*Answer:* Requiring heavy infrastructure Docker stacks just to boot the application creates high onboarding friction and blocks resource-constrained environments. By wrapping graph storage (`knowledge_graph.json`) and hybrid retrieval (`HybridRetriever`) behind clean repository interfaces, local development works zero-config on Python + SQLite while retaining optional configuration paths for Neo4j and Qdrant.

**Q4: How does NexusAI protect against prompt/file-upload abuse and broken access control?**
*Answer:* Every non-health endpoint requires a valid JWT verified via `PyJWT` against a `revoked_tokens` table, password verification uses Argon2id (`argon2-cffi`), first-user `ADMIN` bootstrap enforces post-bootstrap mass-assignment rejection (`403`), roles (`ADMIN`/`ANALYST`/`VIEWER`) are checked server-side on FastAPI routes, and uploads sanitize path traversal (`sanitize_filename`), verify `%PDF-` magic headers / UTF-8 JSON validity / zero null bytes, and write under UUID filenames inside `UPLOAD_STORAGE_DIR`.

**Q5: What are the honest limitations and next steps for production readiness?**
*Answer:* Live Docker Compose builds, live PostgreSQL migrations/failover, and stochastic live OpenAI/Anthropic/Ollama benchmark runs were not executed in this environment because those external runtimes/credentials are unavailable locally. Before multi-worker production scale-out, rate limiting (`RateLimiterState`) should move from process-local memory to Redis and `COOKIE_SECURE=true` should be paired with TLS termination.
