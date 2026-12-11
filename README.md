# NexusAI — Multi-Agent Financial & Supply Chain Risk Intelligence

> **Connecting Financial Intelligence with Supply Chain Decisions.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](https://opensource.org/licenses/MIT)
[![Python: 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-61DAFB.svg)](https://react.dev/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.0-3178C6.svg)](https://www.typescriptlang.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4-38B2AC.svg)](https://tailwindcss.com/)

---

## 1. Executive Summary & Problem Statement

Modern enterprises frequently analyze corporate financial health and supply-chain operations in operational silos. However, a localized disruption at a single Tier-1 or Tier-2 supplier cascades directly into inventory depletion, assembly stalls, revenue shortfalls, and liquidity crunches—eventually threatening debt covenants.

**NexusAI** bridges this critical gap. Powered by a coordinated multi-agent orchestration architecture (**LangGraph**), NexusAI pairs deterministic mathematical financial and operational engines with evidence-grounded agent reasoning to identify, trace, simulate, and mitigate cross-domain risks.

---

## 2. Multi-Agent Architecture

NexusAI deploys a **Supervisor Agent** and six specialized agents:

1. **Supervisor / Orchestrator Agent**: Decomposes natural-language investigation directives, coordinates task delegation, merges findings, detects contradictions, and enforces completion criteria.
2. **Financial Intelligence Agent**: Computes deterministic liquidity ratios (Current, Quick, Cash), Altman Z-score solvency, cash conversion cycles (DSO, DIO, DPO), and translates supply shock into dollar exposure.
3. **Supplier Intelligence Agent**: Analyzes supplier concentration via the Herfindahl-Hirschman Index (HHI), flags single-source dependencies, audits lead-time variances, and evaluates geographic risk.
4. **Operational Intelligence Agent**: Evaluations of safety stock buffers, daily burn rates, stockout horizons, logistics choke points, and plant capacity bottlenecks.
5. **Scenario Simulation Agent**: Executes deterministic shock simulations (e.g., a 45-day facility halt), comparing baseline vs. stressed metrics across working capital and downtime.
6. **Critic / Verification Agent**: Audits every factual claim against retrieved evidence, flags unsupported assertions, verifies arithmetic consistency, and assigns confidence ratings.
7. **Intelligence Report Agent**: Synthesizes verified findings into executive summaries, prioritized mitigation matrices with human-in-the-loop (HITL) approval gates, and downloadable structured/PDF reports.

---

## 3. Signature Feature: Cross-Domain Risk Reasoning

NexusAI explicitly traces and explains the cascading failure path:
$$\text{Supplier Disruption} \longrightarrow \text{Material Shortage} \longrightarrow \text{Inventory Depletion} \longrightarrow \text{Production Delay} \longrightarrow \text{Revenue Loss} \longrightarrow \text{Cash Flow Pressure} \longrightarrow \text{Covenant Breach}$$

---

## 4. Repository Structure

```
NexusAI/
├── backend/
│   ├── alembic/             # Database schema migrations
│   ├── app/
│   │   ├── api/v1/          # Authenticated REST & SSE endpoints (health, auth, analytics, investigations, graph, scenarios, evaluation, jobs)
│   │   ├── core/            # Settings, sync SQLAlchemy DB, hardened LLM provider
│   │   ├── security/        # Argon2id hashing, JWT rotation/revocation, RBAC & middleware
│   │   ├── services/        # Persistent BackgroundJobManager
│   │   ├── models/          # SQLAlchemy ORM schemas
│   │   ├── schemas/         # Pydantic validation schemas
│   │   ├── agents/          # LangGraph multi-agent implementations
│   │   ├── analytics/       # Deterministic financial, supplier, operational, propagation & simulation engines
│   │   ├── graph/           # Dynamic NetworkX knowledge graph & entity resolution
│   │   ├── rag/             # Document ingestion, hybrid retrieval & evidence tracking
│   │   └── evaluation/      # 4-configuration benchmarking, scenario benchmarks & ablation engine
│   ├── tests/               # Pytest unit, integration, and Phase 8 security/E2E suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Dark navy UI components, AuthModal, ErrorBoundary
│   │   ├── pages/           # 11 lazy-loaded interactive enterprise workspaces
│   │   ├── services/        # JWT-aware API client (automatic 401 refresh) & SSE handler
│   │   └── types/           # TypeScript interfaces
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
├── scripts/
│   └── backup_restore.py    # Checksummed SQLite, graph JSON, uploads & experiment backup/restore
├── datasets/
│   └── synthetic/           # Realistic demonstration data (Apex Global Technologies)
├── docs/
│   └── architecture_and_roadmap.md
├── DEPLOYMENT_GUIDE.md
├── DEVELOPMENT_PROGRESS.md
└── docker-compose.yml
```

---

## 5. Quickstart & Deployment

### Prerequisites
- Python 3.11+ and Node.js 20+ (or Docker Engine 24+ & Docker Compose v2)

### Option A: Local Development
```bash
# Backend setup
pip install -r backend/requirements.txt
alembic upgrade head
uvicorn backend.app.main:app --reload --port 8000

# Frontend setup (new terminal)
cd frontend
npm ci
npm run build
npm run dev
```
Backend API docs: `http://localhost:8000/docs` | Frontend UI: `http://localhost:3000`

### Option B: Docker Compose
```bash
cp .env.example .env
# Generate and set SECRET_KEY inside .env before running
docker compose up -d --build
```
See [DEPLOYMENT_GUIDE.md](file:///c:/Users/aksha/Downloads/NexusAI/DEPLOYMENT_GUIDE.md) for PostgreSQL profile instructions, first-user `ADMIN` bootstrap authentication, health probes, and checksummed backup/recovery commands.

---

## 6. Development Milestones

- [Phase 1–8 Progress Log](file:///c:/Users/aksha/Downloads/NexusAI/DEVELOPMENT_PROGRESS.md)
- [Phase 8 Security Report](file:///c:/Users/aksha/Downloads/NexusAI/PHASE_8_SECURITY_REPORT.md)
- [Phase 8 Final Report](file:///c:/Users/aksha/Downloads/NexusAI/PHASE_8_FINAL_REPORT.md)
