# Multi-Agent Architecture (LangGraph)

NexusAI orchestrates **7 specialized nodes** (1 Supervisor + 6 Specialist Agents) sharing a strongly typed state object (`InvestigationState` in `backend/app/orchestration/state.py`).

---

## 1. Execution Workflow

```mermaid
flowchart TD
    Start([POST /api/v1/investigations/{id}/run]) --> Sup[Supervisor / Orchestrator]
    Sup --> Fin[Financial Intelligence Agent]
    Sup --> Supp[Supplier Intelligence Agent]
    Sup --> Ops[Operational Intelligence Agent]

    Fin --> Sup
    Supp --> Sup
    Ops --> Sup

    Sup -->|After Supplier & Ops Ready| Scen[Scenario Simulation Agent]
    Scen --> Sup
    Sup --> Critic[Critic / Verification Agent]

    Critic -->|Rejected & retry_count < max_retries| Sup
    Critic -->|Verified or Bounded Exit| Rep[Intelligence Report Agent]
    Rep --> End([Executive Report + Evidence + Recommendations])
```

---

## 2. Agent Responsibilities & Tool Grounding

| Agent | Module | Inputs Consumed | Deterministic & Evidence Calls |
|---|---|---|---|
| **Supervisor Agent** | `backend/app/agents/supervisor.py` | User query, completed subtasks, critic status | Plans subtasks, tracks `retry_count` (`max_retries = 2`), prevents infinite loops, merges state |
| **Financial Intelligence Agent** | `backend/app/agents/financial_agent.py` | Target entity, financial CSV/payload, RAG docs | Calls `FinancialIntelligenceEngine.analyze(...)` + RAG retrieval (`FINANCIAL`) |
| **Supplier Intelligence Agent** | `backend/app/agents/supplier_agent.py` | Supplier records, RAG docs, graph nodes | Calls `SupplierRiskEngine.analyze(...)` + RAG retrieval (`SUPPLIER`) + connector/graph lookups |
| **Operational Intelligence Agent** | `backend/app/agents/operational_agent.py` | Inventory/BOM records, RAG docs | Calls `OperationalIntelligenceEngine.analyze(...)` + stockout/bottleneck analysis |
| **Scenario Simulation Agent** | `backend/app/agents/scenario_agent.py` | Supplier + Operational outputs, graph context | Calls `ScenarioSimulationEngine.simulate(...)` and `CrossDomainPropagationEngine.trace_disruption(...)` |
| **Critic / Verification Agent** | `backend/app/agents/critic_agent.py` | All specialist findings, retrieved citations | Deterministic rule checks: missing citations, arithmetic mismatch, contradictions, unsupported confidence |
| **Report Agent** | `backend/app/agents/report_agent.py` | Verified findings, unresolved Critic warnings | Synthesizes structured `ExecutiveReport` with epistemic breakdown and mitigation actions |

---

## 3. Fail-Closed LLM Provider Handling

- All agents invoke `LLMProvider` (`backend/app/core/llm_provider.py`).
- **Demo Mode (`NEXUS_DEMO_MODE=true`, `DEFAULT_LLM_PROVIDER=demo`):** Specialist deterministic engines run at 100% fidelity while prose summaries are generated deterministically and explicitly labeled as demo outputs.
- **Live Mode (`openai`, `anthropic`, `ollama`):** Calls execute with configurable `LLM_TIMEOUT_SECONDS` and bounded exponential-backoff retries (`LLM_MAX_RETRIES`). If credentials are missing or upstream requests fail and `ALLOW_LIVE_FALLBACK_TO_DEMO=false`, `LLMProviderError` is raised explicitly rather than fabricating mock prose.
