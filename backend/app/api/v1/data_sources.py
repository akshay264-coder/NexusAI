import csv
import hashlib
import io
import json
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from pypdf import PdfReader
from sqlalchemy.orm import Session

from backend.app.core.audit import record_audit_event
from backend.app.core.database import get_db
from backend.app.graph.builder import get_graph_engine
from backend.app.models.investigation import (
    UploadedDataRecord,
    UploadedDataSource,
    User,
)
from backend.app.rag.retriever import default_retriever
from backend.app.schemas.graph import (
    EdgeProvenance,
    GraphEdge,
    GraphNode,
    NodeType,
    ProvenanceType,
    RelationshipType,
)
from backend.app.schemas.rag import DocumentChunk
from backend.app.security.auth import UserRole, require_roles

router = APIRouter(prefix="/data-sources", tags=["Data Source Ingestion"])

ALLOWED_EXTENSIONS = {".csv", ".json", ".pdf"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

MAPPING_HINTS: Dict[str, Tuple[str, ...]] = {
    "supplier_id": ("supplier_id", "vendor_id", "supp_id", "id", "code"),
    "supplier_name": ("supplier_name", "vendor_name", "supplier", "vendor", "company", "name"),
    "region": ("region", "country", "location", "geography", "market"),
    "revenue": ("revenue", "exposure", "annual_spend_usd", "spend", "amount", "value", "sales", "value_usd"),
    "risk_score": ("risk_score", "criticality_score", "score", "risk", "risk_level"),
}


def _slug(val: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "-", str(val).upper()).strip("-")[:48] or "ITEM"


def _sanitize_filename(raw_name: Optional[str]) -> str:
    if not raw_name:
        return "upload.csv"
    clean = Path(raw_name.replace("\\", "/")).name
    clean = re.sub(r"[\x00-\x1f\x7f]", "", clean).strip()
    if not clean or clean in {".", ".."}:
        return "upload.csv"
    return clean[:200]


def _decode_bytes(content: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", errors="replace")


def _suggest_mapping(columns: List[str]) -> Dict[str, str]:
    suggested: Dict[str, str] = {}
    lower_map = {c.lower().strip(): c for c in columns}
    for target, hints in MAPPING_HINTS.items():
        for hint in hints:
            if hint in lower_map:
                suggested[target] = lower_map[hint]
                break
        if target not in suggested:
            for col in columns:
                cl = col.lower()
                if any(h in cl for h in hints if len(h) >= 4):
                    suggested[target] = col
                    break
    return suggested


def _parse_upload(filename: str, content: bytes) -> Tuple[str, List[str], List[Dict[str, Any]], int]:
    """Parse CSV, JSON, or PDF into normalized (file_type, columns, records, skipped_rows)."""
    safe_name = _sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext or 'none'}'. Allowed types: .csv, .json, .pdf")

    if len(content) == 0:
        raise ValueError("Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError(f"File exceeds maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")

    records: List[Dict[str, Any]] = []
    columns: List[str] = []
    skipped = 0

    if ext == ".csv":
        text = _decode_bytes(content)
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise ValueError("CSV file has no header row.")
        columns = [str(c).strip() for c in reader.fieldnames if c is not None]
        for idx, row in enumerate(reader, start=1):
            cleaned = {str(k).strip(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k is not None}
            if not any(v not in (None, "") for v in cleaned.values()):
                skipped += 1
                continue
            row_text = " | ".join(f"{k}: {v}" for k, v in cleaned.items() if v not in (None, ""))
            records.append(
                {
                    "page_or_row": f"row:{idx}",
                    "record_index": idx,
                    "payload": cleaned,
                    "text_chunk": row_text,
                }
            )
        return "csv", columns, records, skipped

    if ext == ".json":
        text = _decode_bytes(content)
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON payload: {exc.msg}")

        if isinstance(parsed, list):
            items = parsed
        elif isinstance(parsed, dict):
            # Support common envelope lists like {"suppliers": [...]} or {"records": [...]}
            list_values = [v for v in parsed.values() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)]
            if len(list_values) == 1:
                items = list_values[0]
            else:
                items = [parsed]
        else:
            raise ValueError("JSON root must be an object or array of objects.")

        col_set: List[str] = []
        for idx, item in enumerate(items):
            if isinstance(item, dict):
                for k in item.keys():
                    ks = str(k)
                    if ks not in col_set:
                        col_set.append(ks)
                item_text = " | ".join(f"{k}: {v}" for k, v in item.items() if v is not None)
                records.append(
                    {
                        "page_or_row": f"item:{idx}",
                        "record_index": idx,
                        "payload": item,
                        "text_chunk": item_text,
                    }
                )
            elif item is not None:
                records.append(
                    {
                        "page_or_row": f"item:{idx}",
                        "record_index": idx,
                        "payload": {"value": item},
                        "text_chunk": str(item),
                    }
                )
            else:
                skipped += 1
        return "json", col_set, records, skipped

    # PDF parsing via pypdf
    if not content.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF signature: file header does not start with %PDF-.")
    try:
        reader = PdfReader(io.BytesIO(content))
    except Exception as exc:
        raise ValueError(f"Failed to read PDF file: {exc}")

    columns = ["page", "text"]
    for page_num, page in enumerate(reader.pages, start=1):
        try:
            extracted = (page.extract_text() or "").strip()
        except Exception:
            extracted = ""
        if not extracted:
            skipped += 1
            continue
        records.append(
            {
                "page_or_row": f"page:{page_num}",
                "record_index": page_num,
                "payload": {"page": page_num, "text": extracted[:2000]},
                "text_chunk": extracted[:4000],
            }
        )
    if not records:
        raise ValueError("No extractable text found in PDF pages.")
    return "pdf", columns, records, skipped


def _to_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    if isinstance(val, (int, float)):
        return float(val)
    cleaned = re.sub(r"[^0-9.\-]", "", str(val))
    try:
        return float(cleaned) if cleaned else None
    except ValueError:
        return None


def _source_to_dict(src: UploadedDataSource) -> Dict[str, Any]:
    return {
        "id": src.id,
        "filename": src.filename,
        "file_type": src.file_type,
        "sha256_hash": src.sha256_hash,
        "size_bytes": src.size_bytes,
        "row_or_page_count": src.row_or_page_count,
        "status": src.status,
        "entity_mapping": src.entity_mapping or {},
        "uploaded_by": src.uploaded_by,
        "created_at": src.created_at.isoformat() if src.created_at else "",
    }


@router.post("/preview")
def preview_data_source(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Validate and preview an uploaded CSV, JSON, or PDF file before committing ingestion."""
    safe_name = _sanitize_filename(file.filename)
    content = file.file.read()
    try:
        file_type, columns, records, skipped_rows = _parse_upload(safe_name, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    sha256 = hashlib.sha256(content).hexdigest()
    existing = db.query(UploadedDataSource).filter(UploadedDataSource.sha256_hash == sha256).first()
    suggested_mapping = _suggest_mapping(columns) if file_type in ("csv", "json") else {}

    samples = [
        {
            "page_or_row": r["page_or_row"],
            "payload": r["payload"],
            "snippet": r["text_chunk"][:240],
        }
        for r in records[:20]
    ]

    return {
        "filename": safe_name,
        "file_type": file_type,
        "size_bytes": len(content),
        "sha256_hash": sha256,
        "duplicate_detected": existing is not None,
        "existing_source_id": existing.id if existing else None,
        "existing_filename": existing.filename if existing else None,
        "columns": columns,
        "total_count": len(records),
        "skipped_rows": skipped_rows,
        "suggested_mapping": suggested_mapping,
        "sample_records": samples,
    }


@router.post("/ingest")
def ingest_data_source(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Ingest a CSV, JSON, or PDF into SQL, the hybrid vector store, and the live knowledge graph."""
    safe_name = _sanitize_filename(file.filename)
    content = file.file.read()
    try:
        file_type, columns, records, skipped_rows = _parse_upload(safe_name, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    mapping: Dict[str, str] = {}
    if column_mapping:
        try:
            raw_map = json.loads(column_mapping)
            if isinstance(raw_map, dict):
                mapping = {str(k): str(v) for k, v in raw_map.items() if v}
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="column_mapping must be valid JSON.")
    elif file_type in ("csv", "json"):
        mapping = _suggest_mapping(columns)

    sha256 = hashlib.sha256(content).hexdigest()
    duplicate = db.query(UploadedDataSource).filter(UploadedDataSource.sha256_hash == sha256).first()

    source_id = str(uuid.uuid4())
    source_row = UploadedDataSource(
        id=source_id,
        filename=safe_name,
        file_type=file_type,
        sha256_hash=sha256,
        size_bytes=len(content),
        row_or_page_count=len(records),
        status="ingested",
        entity_mapping=mapping,
        uploaded_by=user.email,
    )
    db.add(source_row)

    chunks_to_index: List[DocumentChunk] = []
    db_records: List[UploadedDataRecord] = []
    for rec in records:
        chunk_id = f"{source_id}-{rec['record_index']}"
        payload = rec["payload"]
        text_chunk = rec["text_chunk"]

        entity_name = None
        if mapping.get("supplier_name") and isinstance(payload, dict):
            entity_name = str(payload.get(mapping["supplier_name"]) or "").strip() or None

        db_records.append(
            UploadedDataRecord(
                id=str(uuid.uuid4()),
                source_id=source_id,
                page_or_row=rec["page_or_row"],
                record_index=rec["record_index"],
                payload_json=payload,
                text_chunk=text_chunk,
                vector_chunk_id=chunk_id,
            )
        )

        chunks_to_index.append(
            DocumentChunk(
                chunk_id=chunk_id,
                doc_id=source_id,
                filename=safe_name,
                chunk_index=rec["record_index"],
                text=text_chunk,
                page_or_row=rec["page_or_row"],
                source_type=f"UPLOADED_{file_type.upper()}",
                entity_associated=entity_name or safe_name,
                entities_mentioned=[entity_name] if entity_name else [],
                metadata={
                    "source_id": source_id,
                    "uploaded": True,
                    "file_type": file_type,
                },
            )
        )

    db.add_all(db_records)
    db.commit()

    # Upsert chunks into existing hybrid retriever / vector store
    vectors_indexed = 0
    if chunks_to_index:
        try:
            default_retriever.insert_chunks(chunks_to_index)
            vectors_indexed = len(chunks_to_index)
        except Exception:
            vectors_indexed = 0

    # Extract & upsert linked entities into live knowledge graph
    engine = get_graph_engine()
    nodes_added = 0
    edges_added = 0

    doc_node_id = f"DOC-UP-{source_id[:8].upper()}"
    if doc_node_id not in engine._nodes:
        engine.add_node(
            GraphNode(
                id=doc_node_id,
                canonical_id=doc_node_id,
                node_type=NodeType.DOCUMENT,
                name=safe_name,
                attributes={
                    "source_id": source_id,
                    "file_type": file_type,
                    "records": len(records),
                    "uploaded": True,
                },
                source_ids=[source_id],
            )
        )
        nodes_added += 1

    comp_node = engine.get_node("COMP-APEX")
    for rec in records:
        payload = rec["payload"]
        if not isinstance(payload, dict):
            continue
        p_or_r = rec["page_or_row"]
        chunk_id = f"{source_id}-{rec['record_index']}"

        supp_id_col = mapping.get("supplier_id")
        supp_name_col = mapping.get("supplier_name")
        region_col = mapping.get("region")
        revenue_col = mapping.get("revenue")
        risk_col = mapping.get("risk_score")

        raw_supp_id = str(payload.get(supp_id_col) or "").strip() if supp_id_col else ""
        raw_supp_name = str(payload.get(supp_name_col) or "").strip() if supp_name_col else ""
        raw_region = str(payload.get(region_col) or "").strip() if region_col else ""
        raw_rev = _to_float(payload.get(revenue_col)) if revenue_col else None
        raw_risk = _to_float(payload.get(risk_col)) if risk_col else None

        target_node_id: Optional[str] = None
        if raw_supp_id or raw_supp_name:
            cand_id = raw_supp_id.upper() if raw_supp_id else f"SUP-UP-{_slug(raw_supp_name)[:20]}"
            node_name = raw_supp_name or raw_supp_id
            attrs: Dict[str, Any] = {"uploaded": True, "source_id": source_id, "page_or_row": p_or_r}
            if raw_region:
                attrs["country"] = raw_region
            if raw_rev is not None:
                attrs["annual_spend_usd"] = raw_rev
            if raw_risk is not None:
                attrs["risk_score"] = raw_risk

            if cand_id in engine._nodes:
                engine.update_node(cand_id, attributes=attrs, source_ids=[source_id])
            else:
                engine.add_node(
                    GraphNode(
                        id=cand_id,
                        canonical_id=cand_id,
                        node_type=NodeType.SUPPLIER,
                        name=node_name,
                        aliases=[node_name, cand_id],
                        attributes=attrs,
                        source_ids=[source_id],
                    )
                )
                nodes_added += 1
            target_node_id = cand_id

            if raw_region:
                country_id = f"COUNTRY-{_slug(raw_region)}"
                if country_id not in engine._nodes:
                    engine.add_node(
                        GraphNode(
                            id=country_id,
                            canonical_id=country_id,
                            node_type=NodeType.COUNTRY,
                            name=raw_region,
                            attributes={"uploaded": True, "source_id": source_id},
                            source_ids=[source_id],
                        )
                    )
                    nodes_added += 1
                loc_edge_id = f"EDGE-UP-LOC-{cand_id}-{country_id}"
                if not engine.get_edge(loc_edge_id):
                    engine.add_edge(
                        GraphEdge(
                            id=loc_edge_id,
                            source_id=cand_id,
                            target_id=country_id,
                            relationship_type=RelationshipType.LOCATED_IN,
                            attributes={"source_id": source_id, "uploaded": True},
                            evidence_ids=[chunk_id],
                            provenance=EdgeProvenance(
                                provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                                source_doc_id=source_id,
                                dataset_name=safe_name,
                                record_id=p_or_r,
                                supporting_text=rec["text_chunk"][:240],
                                extraction_method="user_upload_ingestion",
                                observation_mode="observed",
                            ),
                            confidence_score=0.95,
                        )
                    )
                    edges_added += 1

            if comp_node:
                dep_edge_id = f"EDGE-UP-DEP-{source_id[:6]}-{cand_id}"
                if not engine.get_edge(dep_edge_id):
                    engine.add_edge(
                        GraphEdge(
                            id=dep_edge_id,
                            source_id=comp_node.id,
                            target_id=cand_id,
                            relationship_type=RelationshipType.DEPENDS_ON,
                            attributes={"source_id": source_id, "uploaded": True},
                            evidence_ids=[chunk_id],
                            provenance=EdgeProvenance(
                                provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                                source_doc_id=source_id,
                                dataset_name=safe_name,
                                record_id=p_or_r,
                                supporting_text=rec["text_chunk"][:240],
                                extraction_method="user_upload_ingestion",
                                observation_mode="observed",
                            ),
                            confidence_score=0.92,
                        )
                    )
                    edges_added += 1

        elif raw_rev is not None or raw_risk is not None:
            metric_id = f"FIN-UP-{source_id[:6].upper()}-{rec['record_index']}"
            if metric_id not in engine._nodes:
                engine.add_node(
                    GraphNode(
                        id=metric_id,
                        canonical_id=metric_id,
                        node_type=NodeType.FINANCIAL_METRIC if raw_rev is not None else NodeType.RISK,
                        name=f"{safe_name} ({p_or_r})",
                        attributes={
                            "source_id": source_id,
                            "uploaded": True,
                            "value_usd": raw_rev,
                            "risk_score": raw_risk,
                        },
                        source_ids=[source_id],
                    )
                )
                nodes_added += 1
            target_node_id = metric_id

        if target_node_id:
            sup_edge_id = f"EDGE-UP-SUP-{doc_node_id}-{target_node_id}"
            if not engine.get_edge(sup_edge_id):
                engine.add_edge(
                    GraphEdge(
                        id=sup_edge_id,
                        source_id=doc_node_id,
                        target_id=target_node_id,
                        relationship_type=RelationshipType.SUPPORTS,
                        attributes={"source_id": source_id, "page_or_row": p_or_r, "uploaded": True},
                        evidence_ids=[chunk_id],
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            source_doc_id=source_id,
                            dataset_name=safe_name,
                            record_id=p_or_r,
                            supporting_text=rec["text_chunk"][:240],
                            extraction_method="user_upload_ingestion",
                            observation_mode="observed",
                        ),
                        confidence_score=0.94,
                    )
                )
                edges_added += 1
        elif comp_node and file_type == "pdf":
            pdf_edge_id = f"EDGE-UP-PDF-{doc_node_id}"
            if not engine.get_edge(pdf_edge_id):
                engine.add_edge(
                    GraphEdge(
                        id=pdf_edge_id,
                        source_id=doc_node_id,
                        target_id=comp_node.id,
                        relationship_type=RelationshipType.SUPPORTS,
                        attributes={"source_id": source_id, "page_or_row": p_or_r, "uploaded": True},
                        evidence_ids=[chunk_id],
                        provenance=EdgeProvenance(
                            provenance_type=ProvenanceType.SOURCE_SUPPORTED,
                            source_doc_id=source_id,
                            dataset_name=safe_name,
                            record_id=p_or_r,
                            supporting_text=rec["text_chunk"][:240],
                            extraction_method="user_upload_ingestion",
                            observation_mode="observed",
                        ),
                        confidence_score=0.90,
                    )
                )
                edges_added += 1

    try:
        engine.save()
    except Exception:
        pass

    record_audit_event(
        db,
        user,
        action="data_source.ingested",
        target_type="data_source",
        target_id=source_id,
        details={
            "filename": safe_name,
            "file_type": file_type,
            "records_ingested": len(db_records),
            "graph_nodes_added": nodes_added,
        },
    )

    return {
        "source_id": source_id,
        "filename": safe_name,
        "file_type": file_type,
        "sha256_hash": sha256,
        "duplicate_detected": duplicate is not None,
        "records_ingested": len(db_records),
        "vectors_indexed": vectors_indexed,
        "graph_nodes_added": nodes_added,
        "graph_edges_added": edges_added,
        "skipped_rows": skipped_rows,
        "entity_mapping": mapping,
        "status": "ingested",
    }


@router.get("")
def list_data_sources(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """List all uploaded & ingested data sources."""
    rows = db.query(UploadedDataSource).order_by(UploadedDataSource.created_at.desc()).all()
    return [_source_to_dict(r) for r in rows]


@router.get("/{source_id}/records")
def get_data_source_records(
    source_id: str,
    page_or_row: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Fetch parsed records for an uploaded source, optionally targeting an exact page_or_row."""
    src = db.query(UploadedDataSource).filter(UploadedDataSource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Data source not found.")

    q = db.query(UploadedDataRecord).filter(UploadedDataRecord.source_id == source_id)
    if page_or_row:
        q = q.filter(UploadedDataRecord.page_or_row == page_or_row)
    total = q.count()
    items = (
        q.order_by(UploadedDataRecord.record_index.asc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "source": _source_to_dict(src),
        "total": total,
        "records": [
            {
                "id": r.id,
                "source_id": r.source_id,
                "page_or_row": r.page_or_row,
                "record_index": r.record_index,
                "payload": r.payload_json,
                "text_chunk": r.text_chunk,
                "vector_chunk_id": r.vector_chunk_id,
            }
            for r in items
        ],
    }


@router.delete("/{source_id}")
def delete_data_source(
    source_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Delete an uploaded data source, its SQL records, vector chunks, and exclusively owned graph entities."""
    src = db.query(UploadedDataSource).filter(UploadedDataSource.id == source_id).first()
    if not src:
        raise HTTPException(status_code=404, detail="Data source not found.")

    db.delete(src)
    db.commit()

    vectors_removed = len(default_retriever._doc_index.get(source_id, []))
    default_retriever.delete_document(source_id)

    engine = get_graph_engine()
    edges_removed = 0
    nodes_removed = 0
    for edge_id, edge in list(engine._edges.items()):
        if edge.provenance.source_doc_id == source_id or edge.attributes.get("source_id") == source_id:
            if engine.remove_edge(edge_id):
                edges_removed += 1

    for node_id, node in list(engine._nodes.items()):
        if node.source_ids == [source_id]:
            if engine.remove_node(node_id):
                nodes_removed += 1
        elif source_id in node.source_ids:
            remaining = [s for s in node.source_ids if s != source_id]
            updated = node.model_copy(update={"source_ids": remaining})
            engine.add_node(updated)

    try:
        engine.save()
    except Exception:
        pass

    record_audit_event(
        db,
        user,
        action="data_source.deleted",
        target_type="data_source",
        target_id=source_id,
        details={"filename": src.filename, "vectors_removed": vectors_removed},
    )

    return {
        "message": f"Deleted data source '{src.filename}'.",
        "source_id": source_id,
        "vectors_removed": vectors_removed,
        "graph_nodes_removed": nodes_removed,
        "graph_edges_removed": edges_removed,
    }
