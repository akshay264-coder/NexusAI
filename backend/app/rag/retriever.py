import math
import re
from typing import List, Dict, Any, Optional
from backend.app.schemas.rag import DocumentChunk, RetrievalQuery, EvidenceSearchResult
from backend.app.rag.embeddings import default_embedding_engine, EmbeddingEngine
from backend.app.core.config import settings


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    """Compute cosine similarity between two unit-normalized vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    return max(-1.0, min(1.0, dot))


def compute_keyword_bm25_score(query: str, text: str) -> float:
    """Compute lightweight BM25-style term frequency score between query and document text."""
    query_tokens = set(re.findall(r"\b\w+\b", query.lower()))
    text_tokens = re.findall(r"\b\w+\b", text.lower())

    if not query_tokens or not text_tokens:
        return 0.0

    score = 0.0
    doc_len = len(text_tokens)
    k1 = 1.5
    b = 0.75
    avg_len = 50.0  # Assumed benchmark chunk length

    for q in query_tokens:
        tf = text_tokens.count(q)
        if tf > 0:
            numerator = tf * (k1 + 1)
            denominator = tf + k1 * (1 - b + b * (doc_len / avg_len))
            score += numerator / denominator

    # Normalize between 0.0 and 1.0
    return min(1.0, score / max(1.0, len(query_tokens) * 2.0))


class HybridRetriever:
    """Hybrid Retrieval engine combining Dense Vector Semantic Search, Keyword BM25, and Metadata Filtering."""

    def __init__(self, embedding_engine: Optional[EmbeddingEngine] = None):
        self.embedding_engine = embedding_engine or default_embedding_engine
        self.chunks: List[DocumentChunk] = []
        self._doc_index: Dict[str, List[DocumentChunk]] = {}
        self.is_qdrant_connected = bool(settings.QDRANT_URL and settings.QDRANT_API_KEY)

    def insert_chunks(self, chunks: List[DocumentChunk]) -> None:
        """Embed and store document chunks in the in-memory vector store."""
        for c in chunks:
            if not c.embedding:
                c.embedding = self.embedding_engine.get_embedding(c.text)

            self.chunks.append(c)
            if c.doc_id not in self._doc_index:
                self._doc_index[c.doc_id] = []
            self._doc_index[c.doc_id].append(c)

    def delete_document(self, doc_id: str) -> bool:
        """Remove all chunks associated with a document ID."""
        if doc_id in self._doc_index:
            del self._doc_index[doc_id]
            self.chunks = [c for c in self.chunks if c.doc_id != doc_id]
            return True
        return False

    def search(self, query: RetrievalQuery) -> List[EvidenceSearchResult]:
        """Perform hybrid retrieval with dense vector matching, BM25 scoring, and metadata filtering."""
        if not self.chunks:
            return []

        query_embedding = self.embedding_engine.get_embedding(query.query)
        scored_candidates = []

        for chunk in self.chunks:
            # 0. Strict company workspace isolation
            if query.company_id is not None:
                chunk_company = chunk.company_id or (chunk.metadata or {}).get("company_id")
                if query.company_id == "demo-apex":
                    # Demo workspace may read demo-apex chunks or legacy untagged seed corpus
                    if chunk_company is not None and chunk_company != "demo-apex":
                        continue
                else:
                    # Real company workspace: ONLY chunks tagged with this exact company_id
                    if chunk_company != query.company_id:
                        continue

            # 1. Metadata Filtering
            if query.filter_entity and chunk.entity_associated:
                if query.filter_entity.lower() not in chunk.entity_associated.lower():
                    continue

            if query.filter_doc_type and chunk.source_type:
                if query.filter_doc_type.upper() != chunk.source_type.upper():
                    continue

            # 2. Dense Semantic Cosine Similarity
            dense_score = 0.0
            if chunk.embedding:
                dense_score = (cosine_similarity(query_embedding, chunk.embedding) + 1.0) / 2.0  # Scale [-1, 1] to [0, 1]

            # 3. Keyword BM25 Score
            bm25_score = compute_keyword_bm25_score(query.query, chunk.text)

            # 4. Hybrid Reciprocal Fusion
            if query.use_hybrid:
                combined_score = round(0.65 * dense_score + 0.35 * bm25_score, 4)
                retrieval_type = "HYBRID"
            else:
                combined_score = round(dense_score, 4)
                retrieval_type = "DENSE_VECTOR"

            if combined_score >= query.min_score:
                scored_candidates.append((chunk, combined_score, retrieval_type))

        # Sort by combined score descending
        scored_candidates.sort(key=lambda x: x[1], reverse=True)

        results: List[EvidenceSearchResult] = []
        for rank, (chunk, score, r_type) in enumerate(scored_candidates[: query.top_k]):
            if score >= 0.70:
                tier = "HIGH"
            elif score >= 0.45:
                tier = "MODERATE"
            else:
                tier = "LOW"

            results.append(
                EvidenceSearchResult(
                    evidence_id=f"EVID-{chunk.chunk_id}",
                    doc_id=chunk.doc_id,
                    doc_name=chunk.filename,
                    page_or_row=chunk.page_or_row,
                    text=chunk.text,
                    score=score,
                    source_type=chunk.source_type,
                    entity_associated=chunk.entity_associated,
                    retrieval_type=r_type,
                    confidence_tier=tier,
                )
            )

        return results

    def evaluate_retrieval(
        self,
        test_queries: List[Dict[str, Any]],
        top_k: int = 5,
    ) -> Dict[str, float]:
        """Evaluate retrieval performance using Recall@K, Precision@K, and Mean Reciprocal Rank (MRR).

        test_queries schema: [{"query": str, "expected_doc_ids": List[str]}]
        """
        if not test_queries:
            return {"precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0}

        precisions = []
        recalls = []
        reciprocal_ranks = []

        for item in test_queries:
            q_text = item["query"]
            expected_ids = set(item.get("expected_doc_ids", []))
            if not expected_ids:
                continue

            query_obj = RetrievalQuery(query=q_text, top_k=top_k)
            search_results = self.search(query_obj)
            retrieved_ids = [r.doc_id for r in search_results]

            hits = sum(1 for rid in retrieved_ids if rid in expected_ids)
            precisions.append(hits / top_k if top_k > 0 else 0.0)
            recalls.append(hits / len(expected_ids) if expected_ids else 0.0)

            # MRR: 1 / rank of first relevant item
            rr = 0.0
            for rank_idx, rid in enumerate(retrieved_ids, start=1):
                if rid in expected_ids:
                    rr = 1.0 / rank_idx
                    break
            reciprocal_ranks.append(rr)

        avg_precision = sum(precisions) / len(precisions) if precisions else 0.0
        avg_recall = sum(recalls) / len(recalls) if recalls else 0.0
        avg_mrr = sum(reciprocal_ranks) / len(reciprocal_ranks) if reciprocal_ranks else 0.0

        return {
            "precision_at_k": round(avg_precision, 4),
            "recall_at_k": round(avg_recall, 4),
            "mrr": round(avg_mrr, 4),
        }


# Global retriever instance
default_retriever = HybridRetriever()
