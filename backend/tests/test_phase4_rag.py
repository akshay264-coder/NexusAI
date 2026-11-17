import io
import pytest
from starlette.datastructures import UploadFile
from backend.app.rag.embeddings import EmbeddingEngine, DeterministicCpuEmbeddingProvider
from backend.app.rag.retriever import HybridRetriever, cosine_similarity, compute_keyword_bm25_score
from backend.app.schemas.rag import DocumentChunk, RetrievalQuery, ConnectorSyncRequest
from backend.app.connectors.sources import CONNECTOR_REGISTRY
from backend.app.agents.financial_agent import FinancialAgent
from backend.app.orchestration.state import InvestigationState
from backend.app.api.v1.documents import (
    upload_document,
    get_document_status,
    search_evidence,
    delete_document,
)
from backend.app.api.v1.connectors import (
    get_connectors_status,
    sync_connector,
)


# ---------------------------------------------------------------------------
# 1. EMBEDDING ENGINE TESTS
# ---------------------------------------------------------------------------

def test_embedding_engine_properties():
    engine = EmbeddingEngine(dimension=384)
    assert engine.dimension == 384

    v1 = engine.get_embedding("Apex Global Technologies balance sheet and liquidity report")
    assert len(v1) == 384

    # Vector should be unit normalized: sum(v^2) == 1.0
    norm = sum(x * x for x in v1)
    assert norm == pytest.approx(1.0, abs=1e-3)

    # Identical text should yield cosine similarity 1.0
    sim_ident = cosine_similarity(v1, v1)
    assert sim_ident == pytest.approx(1.0, abs=1e-4)

    # Semantically related text should score higher than unrelated text
    v_related = engine.get_embedding("Corporate balance sheet and working capital cash flow")
    v_unrelated = engine.get_embedding("Fresh strawberries and citrus orchard cultivation")

    sim_rel = cosine_similarity(v1, v_related)
    sim_unrel = cosine_similarity(v1, v_unrelated)
    assert sim_rel > sim_unrel


def test_batch_embeddings_and_caching():
    engine = EmbeddingEngine(dimension=384)
    texts = ["Supplier procurement contract", "Inventory safety stock calculation"]

    batch = engine.get_batch_embeddings(texts)
    assert len(batch) == 2
    assert len(batch[0]) == 384
    assert len(batch[1]) == 384

    # Repeated query should be served from cache
    cached = engine.get_embedding(texts[0])
    assert cached == batch[0]


# ---------------------------------------------------------------------------
# 2. VECTOR & HYBRID RETRIEVAL TESTS
# ---------------------------------------------------------------------------

def test_hybrid_retriever_search_and_filtering():
    retriever = HybridRetriever()

    c1 = DocumentChunk(
        chunk_id="CHUNK-01",
        doc_id="DOC-FIN-01",
        filename="10q_filing.pdf",
        chunk_index=0,
        text="Apex Global Technologies Q4 Revenue was $155,000,000 with strong operating cash flow of $21.2M.",
        page_or_row="Page 1",
        source_type="FINANCIAL_STATEMENT",
        entity_associated="Apex Global Technologies",
    )
    c2 = DocumentChunk(
        chunk_id="CHUNK-02",
        doc_id="DOC-SUPP-01",
        filename="supplier_master.csv",
        chunk_index=0,
        text="Pacific Silicon Foundry in Taiwan supplies 5nm edge microcontrollers with 45 days lead time.",
        page_or_row="Row 2",
        source_type="SUPPLIER_CONTRACT",
        entity_associated="Pacific Silicon Foundry",
    )
    retriever.insert_chunks([c1, c2])

    # Search for revenue
    res_fin = retriever.search(RetrievalQuery(query="revenue operating cash flow", top_k=2))
    assert len(res_fin) >= 1
    assert res_fin[0].doc_id == "DOC-FIN-01"
    assert "155,000,000" in res_fin[0].text

    # Search with metadata filtering
    res_filtered = retriever.search(
        RetrievalQuery(
            query="semiconductors and microcontrollers",
            filter_doc_type="SUPPLIER_CONTRACT",
            top_k=2,
        )
    )
    assert len(res_filtered) == 1
    assert res_filtered[0].doc_id == "DOC-SUPP-01"

    # Evaluate retrieval metrics (Recall, Precision, MRR)
    eval_metrics = retriever.evaluate_retrieval(
        test_queries=[
            {"query": "revenue cash flow", "expected_doc_ids": ["DOC-FIN-01"]},
            {"query": "pacific silicon foundry taiwan", "expected_doc_ids": ["DOC-SUPP-01"]},
        ],
        top_k=2,
    )
    assert eval_metrics["precision_at_k"] > 0
    assert eval_metrics["recall_at_k"] > 0
    assert eval_metrics["mrr"] == 1.0


def test_document_deletion():
    retriever = HybridRetriever()
    c = DocumentChunk(
        chunk_id="TEMP-01",
        doc_id="DOC-TEMP",
        filename="temp.txt",
        chunk_index=0,
        text="Temporary confidential data",
        page_or_row="Section 1",
        source_type="RISK_REPORT",
    )
    retriever.insert_chunks([c])
    assert len(retriever.chunks) == 1

    deleted = retriever.delete_document("DOC-TEMP")
    assert deleted is True
    assert len(retriever.chunks) == 0


# ---------------------------------------------------------------------------
# 3. EXTERNAL DATA CONNECTORS TESTS
# ---------------------------------------------------------------------------

def test_external_connectors_sync_and_status():
    # 1. SEC EDGAR
    sec = CONNECTOR_REGISTRY["sec-edgar"]
    sec_records = sec.sync("Apex Global Technologies")
    assert len(sec_records) >= 1
    sec_status = sec.get_status()
    assert sec_status.is_available is True
    assert sec_status.records_synced >= 1

    # 2. UN Comtrade
    comtrade = CONNECTOR_REGISTRY["un-comtrade"]
    ct_records = comtrade.sync("Semiconductors")
    assert len(ct_records) >= 2
    assert "commodity_code" in ct_records[0]

    # 3. Open Supply Hub
    osh = CONNECTOR_REGISTRY["open-supply-hub"]
    osh_records = osh.sync("Electronics")
    assert len(osh_records) >= 2
    assert "facility_name" in osh_records[0]

    # 4. World Bank
    wb = CONNECTOR_REGISTRY["world-bank"]
    wb_records = wb.sync("Taiwan")
    assert len(wb_records) >= 2
    assert "indicator_code" in wb_records[0]


# ---------------------------------------------------------------------------
# 4. AGENT RAG INTEGRATION TESTS
# ---------------------------------------------------------------------------

def test_agent_rag_evidence_integration():
    agent = FinancialAgent()
    state: InvestigationState = {
        "investigation_id": "TEST-RAG-01",
        "user_query": "Audit revenue and current ratio",
        "target_company": "Apex Global Technologies",
        "input_datasets": {},
        "scenario_parameters": {},
        "financial_findings": None,
        "supplier_findings": None,
        "operational_findings": None,
        "scenario_findings": None,
        "propagation_findings": None,
        "evidence_references": [],
        "contradictions": [],
        "critic_approved": False,
        "critic_feedback": None,
        "verification_results": None,
        "final_report": None,
        "investigation_status": "CREATED",
        "active_subtasks": [],
        "completed_subtasks": [],
        "current_phase": "INIT",
        "next_agent": None,
        "retry_count": 0,
        "max_retries": 2,
        "agent_execution_history": [],
        "created_at": "2026-11-17T22:00:00Z",
        "updated_at": "2026-11-17T22:00:00Z",
    }

    updated_state = agent.execute(state)
    evidence = updated_state["evidence_references"]
    assert len(evidence) >= 2
    # Verify that evidence items preserve source, text, and confidence
    for ev in evidence:
        assert ev["id"] is not None
        assert ev["source_name"] is not None
        assert ev["extracted_text"] is not None
        assert ev["confidence_score"] > 0


# ---------------------------------------------------------------------------
# 5. API ENDPOINTS TESTS
# ---------------------------------------------------------------------------

def test_documents_api_and_connectors_endpoints():
    # 1. Document Upload (CSV)
    raw_csv = b"part_id,part_name,stock\nPART-01,Test Part,500\n"
    upload_file = UploadFile(filename="test_inventory.csv", file=io.BytesIO(raw_csv))
    upload_res = upload_document(file=upload_file, entity_association="Apex Global Technologies")

    assert upload_res.status == "PROCESSED"
    assert upload_res.total_chunks >= 1
    doc_id = upload_res.doc_id

    # 2. Get Document Status
    status_res = get_document_status(doc_id)
    assert status_res["status"] == "PROCESSED"
    assert status_res["total_chunks"] >= 1

    # 3. Hybrid Search
    search_res = search_evidence(RetrievalQuery(query="Test Part stock", top_k=3))
    assert len(search_res) >= 1
    assert "Test Part" in search_res[0].text

    # 4. Delete Document
    del_res = delete_document(doc_id)
    assert "deleted successfully" in del_res["message"]

    # 5. Connectors Status
    conn_status = get_connectors_status()
    assert len(conn_status) == 4
    for cs in conn_status:
        assert cs.is_available is True

    # 6. Connector Sync
    sync_res = sync_connector(source="sec-edgar", payload=ConnectorSyncRequest())
    assert sync_res["records_ingested"] >= 1
    assert sync_res["is_demo_fallback"] is True
