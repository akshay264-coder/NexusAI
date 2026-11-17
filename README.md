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
4. **Operational Intelligence Agent**: Evaluates safety stock buffers, daily burn rates, stockout horizons, logistics choke points, and plant capacity bottlenecks.
5. **Scenario Simulation Agent**: Executes deterministic shock simulations (e.g., a 45-day facility halt), comparing baseline vs. stressed metrics across working capital and downtime.
6. **Critic / Verification Agent**: Audits every factual claim against retrieved evidence, flags unsupported assertions, verifies arithmetic consistency, and assigns confidence ratings.
7. **Intelligence Report Agent**: Synthesizes verified findings into executive summaries, prioritized mitigation matrices with human-in-the-loop (HITL) approval gates, and downloadable PDF reports.

---

## 3. Signature Feature: Cross-Domain Risk Reasoning

NexusAI explicitly traces and explains the cascading failure path:
$$\text{Supplier Disruption} \longrightarrow \text{Material Shortage} \longrightarrow \text{Inventory Depletion} \longrightarrow \text{Production Delay} \longrightarrow \text{Revenue Loss} \longrightarrow \text{Cash Flow Pressure} \longrightarrow \text{Covenant Breach}$$

---

## 4. Repository Structure

```
NexusAI/
├── backend/
│   ├── app/
│   │   ├── api/v1/          # REST & streaming endpoints (health, investigations, scenarios, etc.)
│   │   ├── core/            # App settings, DB session factory, security
│   │   ├── models/          # SQLAlchemy ORM schemas
│   │   ├── schemas/         # Pydantic validation schemas
│   │   ├── agents/          # LangGraph multi-agent implementations
│   │   ├── simulation/      # Deterministic mathematical shock simulator
│   │   ├── knowledge_graph/ # NetworkX / Neo4j graph traversal engine
│   │   ├── rag/             # Vector retrieval and evidence tracking
│   │   └── evaluation/      # Benchmark engine (Single vs Multi-agent vs Baseline)
│   ├── tests/               # Pytest suite
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Enterprise dark navy UI components (Sidebar, Header, etc.)
│   │   ├── pages/           # 10 core enterprise views
│   │   ├── services/        # API client and streaming handlers
│   │   └── types/           # TypeScript interfaces
│   ├── package.json
│   └── vite.config.ts
├── datasets/
│   └── synthetic/           # Realistic enterprise demonstration data (Apex Global Technologies)
├── docs/
│   └── architecture_and_roadmap.md # Detailed 10-point technical specification
├── DEVELOPMENT_PROGRESS.md  # Live development milestone tracker
└── docker-compose.yml
```

---

## 5. Quickstart & Local Execution

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm

### 1. Backend Setup
```bash
# Optional: create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: .\venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt

# Run backend test suite
python -m pytest backend/tests/test_phase1_foundation.py -v

# Start FastAPI development server
uvicorn backend.app.main:app --reload --port 8000
```
Backend API interactive docs: `http://localhost:8000/docs`

### 2. Frontend Setup
```bash
cd frontend
npm install
npm run build   # Type-check and build
npm run dev     # Start Vite development server
```
Frontend Web Dashboard: `http://localhost:3000`

---

## 6. Development Milestones

Track live implementation progress in [DEVELOPMENT_PROGRESS.md](file:///c:/Users/aksha/Downloads/NexusAI/DEVELOPMENT_PROGRESS.md).
