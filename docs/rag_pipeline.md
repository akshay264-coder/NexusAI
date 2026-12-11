# RAG Pipeline & Evidence Provenance

NexusAI implements evidence-grounded retrieval (`backend/app/rag/`) designed to preserve tabular numerical data and full citation lineage.

---

## 1. Document Ingestion (`backend/app/rag/ingestion.py`)

- **Supported Formats:** `.pdf` (`pypdf`), `.csv`, `.json`, `.txt`, `.md`.
- **Security Validation:** Sanitizes filenames (`sanitize_filename`), rejects non-allowlisted extensions, enforces 25 MB document size cap, verifies `%PDF-` magic headers, parses `.json` UTF-8 validity, rejects null bytes inside text/CSV files, and stores uploads under generated UUID filenames inside `UPLOAD_STORAGE_DIR`.
- **Chunking & Table Preservation:** CSV rows retain column headers per row chunk to prevent orphaned numeric values; text chunks apply configurable size (`500` chars) and overlap (`50` chars), recording page/row references and SHA-256 content hashes for duplicate detection.

---

## 2. Embeddings & Hybrid Retrieval (`embeddings.py`, `retriever.py`)

- **Embedding Abstraction:** Deterministic hash-projection CPU-compatible embeddings (with caching) allow zero-GPU offline operation; architecture supports plugging in Sentence Transformers when desired.
- **Hybrid Scoring:** Combines vector cosine similarity with keyword/lexical overlap and metadata filters (`doc_id`, `entity_association`, `source_type`).
- **Qdrant Fallback Transparency:** Uses Qdrant when `QDRANT_URL` is configured and reachable; otherwise uses local hybrid in-memory index and explicitly reports `Local Hybrid Vector Fallback` via `/api/v1/health`.

---

## 3. External Data Connectors (`backend/app/connectors/`)

Modular connectors integrate metadata/records from:
- **SEC EDGAR**
- **Open Supply Hub**
- **UN Comtrade**
- **World Bank Open Data**

Each connector normalizes incoming records with timestamps and source provenance and explicitly marks archival/synthetic fallback mode when live endpoints are unreachable or API keys are unset.
