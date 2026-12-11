# Knowledge Graph & Cross-Domain Risk Propagation

NexusAI constructs a typed directed property graph using **NetworkX** (`backend/app/graph/engine.py`) with JSON persistence (`data/knowledge_graph.json`) and optional Neo4j adapter support (`USE_IN_MEMORY_GRAPH=false`).

---

## 1. Typed Node & Relationship Schema

Schemas live in `backend/app/schemas/graph.py`:
- **Node Types (`NodeType`):** `Company`, `Supplier`, `Facility`, `Product`, `Component`, `Material`, `Country`, `Port`, `FinancialMetric`, `InventoryItem`, `Risk`, `Event`, `Document`, `Scenario`.
- **Relationship Types (`RelationshipType`):** `SUPPLIES`, `PRODUCES`, `LOCATED_IN`, `DEPENDS_ON`, `USES_COMPONENT`, `STORED_AT`, `SHIPS_THROUGH`, `EXPOSED_TO`, `AFFECTS`, `CAUSES`, `SUPPORTS`, `DERIVED_FROM`, `MITIGATES`.
- **Provenance Taxonomy:** Every edge records `provenance_status` (`SOURCE_SUPPORTED`, `CALCULATED`, `INFERRED`, or `ASSUMED`), `evidence_ids`, `extraction_method`, and bounded `confidence_score` (`0.0–1.0`).

---

## 2. Entity Resolution (`backend/app/graph/resolution.py`)

Before linking multi-source datasets or document entities, `EntityResolver` runs a 5-step deterministic pipeline:
1. Exact canonical ID match (`SUP-001`).
2. Exact normalized string match (whitespace trimming + legal suffix normalization such as `Ltd`, `Inc`, `Co`).
3. Known alias dictionary lookup.
4. Conservative similarity scoring (`difflib.SequenceMatcher`) above configurable threshold.
5. Explicit `UNRESOLVED` / `AMBIGUOUS` classification returning candidate matches rather than silently merging uncertain entities.

---

## 3. Cross-Domain Risk Propagation (`backend/app/analytics/propagation.py`)

```mermaid
flowchart LR
    S["Supplier Disruption (SUP-001)"] -->|SUPPLIES| C["Component Shortage (PART-MCU-88)"]
    C -->|USES_COMPONENT| I["Inventory Buffer Depletion (30 DoS)"]
    I -->|AFFECTS| P["Production Downtime (15 Days)"]
    P -->|CAUSES| R["Revenue Exposure ($18.75M)"]
    R -->|EXPOSED_TO| F["Working Capital & Liquidity Pressure"]
```

- Uses cycle-safe BFS/DFS multi-hop traversal (`GET /api/v1/graph/trace/{entity_id}` and `POST /api/v1/analytics/propagation`).
- Unknown entity queries return `found: false` instead of falling back to a hardcoded supplier.
- Downstream financial dollar values are computed deterministically from operational inventory buffers (`inventory_operations.csv`) and baseline financial statements (`financial_statements.csv`), never fabricated by the LLM.
