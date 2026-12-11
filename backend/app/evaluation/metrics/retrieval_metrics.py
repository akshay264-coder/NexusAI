import math
from typing import Dict, List, Optional
from backend.app.evaluation.models import EvidenceFixture


def compute_retrieval_metrics(
    fixtures: List[EvidenceFixture],
    retrieved_doc_ids: List[str],
    top_k: int = 3,
) -> Dict[str, Optional[float]]:
    """Compute Precision@K, Recall@K, MRR, and NDCG@K against graded fixture relevance."""
    if not fixtures:
        return {
            "precision_at_k": None,
            "recall_at_k": None,
            "mrr": None,
            "ndcg": None,
        }

    rel_map = {f.doc_id: f.relevance for f in fixtures}
    relevant_docs = {f.doc_id for f in fixtures if f.relevance > 0}
    if not relevant_docs:
        return {
            "precision_at_k": None,
            "recall_at_k": None,
            "mrr": None,
            "ndcg": None,
        }

    top_docs = retrieved_doc_ids[:top_k]
    if not top_docs:
        return {
            "precision_at_k": 0.0,
            "recall_at_k": 0.0,
            "mrr": 0.0,
            "ndcg": 0.0,
        }

    # Deduplicate retrieved doc IDs preserving rank order
    seen = []
    for doc_id in top_docs:
        if doc_id not in seen:
            seen.append(doc_id)

    hits = sum(1 for d in seen if d in relevant_docs)
    precision = round(hits / min(top_k, len(top_docs)), 4)
    recall = round(hits / len(relevant_docs), 4)

    mrr = 0.0
    for idx, d in enumerate(seen, start=1):
        if d in relevant_docs:
            mrr = round(1.0 / idx, 4)
            break

    # DCG@K and Ideal DCG@K
    dcg = 0.0
    for idx, d in enumerate(seen, start=1):
        rel = rel_map.get(d, 0)
        if rel > 0:
            dcg += (2**rel - 1) / math.log2(idx + 1)

    ideal_rels = sorted([f.relevance for f in fixtures if f.relevance > 0], reverse=True)[:top_k]
    idcg = sum((2**rel - 1) / math.log2(idx + 1) for idx, rel in enumerate(ideal_rels, start=1))
    ndcg = round(dcg / idcg, 4) if idcg > 0 else 0.0

    return {
        "precision_at_k": precision,
        "recall_at_k": recall,
        "mrr": mrr,
        "ndcg": ndcg,
    }
