import csv
import hashlib
import io
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from pypdf import PdfReader
from sqlalchemy.orm import Session

from backend.app.core.audit import record_audit_event
from backend.app.core.database import get_db
from backend.app.core.workspace import get_active_company, get_active_company_for_write
from backend.app.graph.builder import get_graph_engine
from backend.app.models.investigation import (
    Company,
    CompanyFinancial,
    CompanyInventory,
    CompanySupplier,
    CompanySupplyLink,
    PdfExtractedSuggestion,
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
from backend.app.security.auth import get_current_user
from backend.app.services.dataset_ingestion import (
    DATASET_SCHEMAS,
    VALID_DATASET_TYPES,
    extract_pdf_suggestions,
    generate_template_bytes,
    get_schema_descriptors,
    parse_xlsx_bytes,
    suggest_mapping_for_dataset,
    validate_dataset_rows,
)

router = APIRouter(prefix="/data-sources", tags=["Data Source Ingestion"])

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".json", ".pdf"}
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


def _suggest_mapping(columns: List[str], dataset_type: Optional[str] = None) -> Dict[str, str]:
    if dataset_type and dataset_type in DATASET_SCHEMAS:
        return suggest_mapping_for_dataset(columns, dataset_type)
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
    """Parse CSV, XLSX, JSON, or PDF into normalized (file_type, columns, records, skipped_rows)."""
    safe_name = _sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"Unsupported file type '{ext or 'none'}'. Allowed types: .csv, .xlsx, .json, .pdf")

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

    if ext == ".xlsx":
        cols, recs, skip = parse_xlsx_bytes(content)
        return "xlsx", cols, recs, skip

    if ext == ".json":
        text = _decode_bytes(content)
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON payload: {exc.msg}")

        if isinstance(parsed, list):
            items = parsed
        elif isinstance(parsed, dict):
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
        "company_id": src.company_id,
        "dataset_type": src.dataset_type,
        "filename": src.filename,
        "file_type": src.file_type,
        "sha256_hash": src.sha256_hash,
        "size_bytes": src.size_bytes,
        "row_or_page_count": src.row_or_page_count,
        "status": src.status,
        "entity_mapping": src.entity_mapping or {},
        "validation_summary": src.validation_summary,
        "uploaded_by": src.uploaded_by,
        "created_at": src.created_at.isoformat() if src.created_at else "",
    }


def _existing_pks_for_company(db: Session, company_id: str, dataset_type: str) -> Tuple[set, Optional[set], Optional[set]]:
    existing_keys = set()
    known_supp: Optional[set] = None
    known_parts: Optional[set] = None
    if dataset_type == "suppliers":
        existing_keys = {(r.supplier_id,) for r in db.query(CompanySupplier.supplier_id).filter(CompanySupplier.company_id == company_id).all()}
    elif dataset_type == "inventory":
        existing_keys = {(r.part_id,) for r in db.query(CompanyInventory.part_id).filter(CompanyInventory.company_id == company_id).all()}
    elif dataset_type == "financials":
        existing_keys = {(r.period,) for r in db.query(CompanyFinancial.period).filter(CompanyFinancial.company_id == company_id).all()}
    elif dataset_type == "links":
        existing_keys = {
            (r.supplier_id, r.part_id, r.product_name)
            for r in db.query(CompanySupplyLink.supplier_id, CompanySupplyLink.part_id, CompanySupplyLink.product_name)
            .filter(CompanySupplyLink.company_id == company_id)
            .all()
        }
        known_supp = {r.supplier_id for r in db.query(CompanySupplier.supplier_id).filter(CompanySupplier.company_id == company_id).all()}
        known_parts = {r.part_id for r in db.query(CompanyInventory.part_id).filter(CompanyInventory.company_id == company_id).all()}
    return existing_keys, known_supp, known_parts


def _persist_typed_rows(
    db: Session,
    company: Company,
    source_id: str,
    filename: str,
    dataset_type: str,
    normalized_rows: List[Dict[str, Any]],
) -> int:
    """Upsert validated normalized rows into typed company dataset tables with source/row provenance."""
    written = 0
    for row in normalized_rows:
        row_ref = row.get("_page_or_row") or "row:1"
        if dataset_type == "suppliers":
            sid = row["supplier_id"]
            existing = (
                db.query(CompanySupplier)
                .filter(CompanySupplier.company_id == company.id, CompanySupplier.supplier_id == sid)
                .first()
            )
            fields = {
                "name": row["name"],
                "country": row.get("country"),
                "category": row.get("category"),
                "tier": row.get("tier"),
                "lead_time_days": row.get("lead_time_days"),
                "single_source": row.get("single_source"),
                "financial_rating": row.get("financial_rating"),
                "reliability_score": row.get("reliability_score"),
                "annual_spend": row.get("annual_spend"),
                "currency": row.get("currency"),
                "source_id": source_id,
                "source_filename": filename,
                "source_row": row_ref,
            }
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
            else:
                db.add(CompanySupplier(company_id=company.id, supplier_id=sid, **fields))
            written += 1

        elif dataset_type == "inventory":
            pid = row["part_id"]
            existing = (
                db.query(CompanyInventory)
                .filter(CompanyInventory.company_id == company.id, CompanyInventory.part_id == pid)
                .first()
            )
            fields = {
                "part_name": row["part_name"],
                "supplier_id": row.get("supplier_id"),
                "current_stock_units": row.get("current_stock_units"),
                "safety_stock_units": row.get("safety_stock_units"),
                "daily_consumption_units": row.get("daily_consumption_units"),
                "reorder_lead_time_days": row.get("reorder_lead_time_days"),
                "unit_cost": row.get("unit_cost"),
                "finished_product": row.get("finished_product"),
                "daily_revenue_impact": row.get("daily_revenue_impact"),
                "currency": row.get("currency"),
                "unit_of_measure": row.get("unit_of_measure"),
                "source_id": source_id,
                "source_filename": filename,
                "source_row": row_ref,
            }
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
            else:
                db.add(CompanyInventory(company_id=company.id, part_id=pid, **fields))
            written += 1

        elif dataset_type == "financials":
            period = row["period"]
            existing = (
                db.query(CompanyFinancial)
                .filter(CompanyFinancial.company_id == company.id, CompanyFinancial.period == period)
                .first()
            )
            fin_keys = [
                "entity_name", "period_start", "period_end", "days_in_period", "currency",
                "revenue", "cogs", "gross_profit", "operating_expenses", "operating_income",
                "net_income", "cash_and_equivalents", "marketable_securities", "accounts_receivable",
                "inventory", "current_assets", "total_assets", "accounts_payable", "short_term_debt",
                "current_liabilities", "long_term_debt", "total_debt", "total_liabilities",
                "total_equity", "retained_earnings", "operating_cash_flow", "market_value_equity",
            ]
            fields = {k: row.get(k) for k in fin_keys}
            if not fields.get("entity_name"):
                fields["entity_name"] = company.name
            fields.update(
                {
                    "source_id": source_id,
                    "source_filename": filename,
                    "source_row": row_ref,
                }
            )
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
            else:
                db.add(CompanyFinancial(company_id=company.id, period=period, **fields))
            written += 1

        elif dataset_type == "links":
            sid, pid, prod = row["supplier_id"], row["part_id"], row["product_name"]
            existing = (
                db.query(CompanySupplyLink)
                .filter(
                    CompanySupplyLink.company_id == company.id,
                    CompanySupplyLink.supplier_id == sid,
                    CompanySupplyLink.part_id == pid,
                    CompanySupplyLink.product_name == prod,
                )
                .first()
            )
            fields = {
                "daily_revenue_impact": row.get("daily_revenue_impact"),
                "allocation_pct": row.get("allocation_pct"),
                "lead_time_days": row.get("lead_time_days"),
                "currency": row.get("currency"),
                "source_id": source_id,
                "source_filename": filename,
                "source_row": row_ref,
            }
            if existing:
                for k, v in fields.items():
                    setattr(existing, k, v)
            else:
                db.add(
                    CompanySupplyLink(
                        company_id=company.id,
                        supplier_id=sid,
                        part_id=pid,
                        product_name=prod,
                        **fields,
                    )
                )
            written += 1
    return written


# ---------------------------------------------------------------------------
# Templates & Schema Descriptors
# ---------------------------------------------------------------------------

@router.get("/schemas")
def list_dataset_schemas(
    _: User = Depends(get_current_user),
):
    """Return canonical dataset schemas for column mapping UI."""
    return {"dataset_types": list(VALID_DATASET_TYPES), "schemas": get_schema_descriptors()}


@router.get("/templates/{dataset_type}")
def download_dataset_template(
    dataset_type: str,
    format: str = Query(default="csv", pattern="^(csv|xlsx)$"),
):
    """Download a CSV or XLSX template for suppliers, inventory, financials, or links."""
    try:
        data, media_type, fname = generate_template_bytes(dataset_type, fmt=format)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{fname}"'},
    )


# ---------------------------------------------------------------------------
# Preview & Ingest (Company-Scoped)
# ---------------------------------------------------------------------------

@router.post("/preview")
def preview_data_source(
    file: UploadFile = File(...),
    dataset_type: Optional[str] = Form(default=None),
    column_mapping: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company_for_write),
):
    """Validate and preview an uploaded CSV, XLSX, JSON, or PDF file before committing ingestion."""
    safe_name = _sanitize_filename(file.filename)
    content = file.file.read()
    try:
        file_type, columns, records, skipped_rows = _parse_upload(safe_name, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    norm_dtype = dataset_type.strip().lower() if dataset_type else None
    if norm_dtype and norm_dtype not in VALID_DATASET_TYPES and norm_dtype != "pdf":
        raise HTTPException(status_code=400, detail=f"Invalid dataset_type '{norm_dtype}'.")

    sha256 = hashlib.sha256(content).hexdigest()
    existing = (
        db.query(UploadedDataSource)
        .filter(UploadedDataSource.company_id == company.id, UploadedDataSource.sha256_hash == sha256)
        .first()
    )

    suggested_mapping = _suggest_mapping(columns, norm_dtype) if file_type in ("csv", "xlsx", "json") else {}
    active_mapping = suggested_mapping
    if column_mapping:
        try:
            raw_map = json.loads(column_mapping)
            if isinstance(raw_map, dict):
                active_mapping = {str(k): str(v) for k, v in raw_map.items() if v}
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="column_mapping must be valid JSON.")

    validation = None
    if norm_dtype in VALID_DATASET_TYPES and file_type in ("csv", "xlsx", "json"):
        existing_keys, known_supp, known_parts = _existing_pks_for_company(db, company.id, norm_dtype)
        val_res = validate_dataset_rows(
            dataset_type=norm_dtype,
            records=records,
            mapping=active_mapping,
            columns=columns,
            existing_keys=existing_keys,
            known_supplier_ids=known_supp,
            known_part_ids=known_parts,
            default_currency=company.default_currency,
        )
        validation = {k: v for k, v in val_res.items() if k != "normalized_rows"}

    pdf_suggestions_preview = extract_pdf_suggestions(records)[:15] if file_type == "pdf" else []

    samples = [
        {
            "page_or_row": r["page_or_row"],
            "payload": r["payload"],
            "snippet": r["text_chunk"][:240],
        }
        for r in records[:20]
    ]

    return {
        "company_id": company.id,
        "dataset_type": norm_dtype,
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
        "validation": validation,
        "pdf_suggestions_preview": pdf_suggestions_preview,
        "sample_records": samples,
    }


@router.post("/ingest")
def ingest_data_source(
    file: UploadFile = File(...),
    column_mapping: Optional[str] = Form(default=None),
    dataset_type: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    company: Company = Depends(get_active_company_for_write),
):
    """Ingest CSV, XLSX, JSON, or PDF into the active company's isolated SQL tables, search index, and graph."""
    safe_name = _sanitize_filename(file.filename)
    content = file.file.read()
    try:
        file_type, columns, records, skipped_rows = _parse_upload(safe_name, content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    norm_dtype = dataset_type.strip().lower() if dataset_type else None
    if norm_dtype and norm_dtype not in VALID_DATASET_TYPES and norm_dtype != "pdf":
        raise HTTPException(status_code=400, detail=f"Invalid dataset_type '{norm_dtype}'.")

    mapping: Dict[str, str] = {}
    if column_mapping:
        try:
            raw_map = json.loads(column_mapping)
            if isinstance(raw_map, dict):
                mapping = {str(k): str(v) for k, v in raw_map.items() if v}
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="column_mapping must be valid JSON.")
    elif file_type in ("csv", "xlsx", "json"):
        mapping = _suggest_mapping(columns, norm_dtype)

    # Strictly validate typed dataset uploads before persisting anything
    validation_summary = None
    normalized_rows: List[Dict[str, Any]] = []
    if norm_dtype in VALID_DATASET_TYPES and file_type in ("csv", "xlsx", "json"):
        existing_keys, known_supp, known_parts = _existing_pks_for_company(db, company.id, norm_dtype)
        val_res = validate_dataset_rows(
            dataset_type=norm_dtype,
            records=records,
            mapping=mapping,
            columns=columns,
            existing_keys=existing_keys,
            known_supplier_ids=known_supp,
            known_part_ids=known_parts,
            default_currency=company.default_currency,
        )
        normalized_rows = val_res.pop("normalized_rows")
        validation_summary = val_res
        if not val_res["is_valid"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "message": f"Validation failed with {val_res['error_count']} blocking error(s). Fix them before ingesting.",
                    "validation": val_res,
                },
            )

    sha256 = hashlib.sha256(content).hexdigest()
    duplicate = (
        db.query(UploadedDataSource)
        .filter(UploadedDataSource.company_id == company.id, UploadedDataSource.sha256_hash == sha256)
        .first()
    )

    source_id = str(uuid.uuid4())
    effective_dtype = norm_dtype or ("pdf" if file_type == "pdf" else "generic")
    source_row = UploadedDataSource(
        id=source_id,
        company_id=company.id,
        dataset_type=effective_dtype,
        filename=safe_name,
        file_type=file_type,
        sha256_hash=sha256,
        size_bytes=len(content),
        row_or_page_count=len(records),
        status="ingested",
        entity_mapping=mapping,
        validation_summary=validation_summary,
        uploaded_by=user.email,
    )
    db.add(source_row)

    chunks_to_index: List[DocumentChunk] = []
    db_records: List[UploadedDataRecord] = []
    for rec in records:
        chunk_id = f"{company.id}-{source_id}-{rec['record_index']}"
        payload = rec["payload"]
        text_chunk = rec["text_chunk"]

        entity_name = None
        name_col = mapping.get("name") or mapping.get("supplier_name") or mapping.get("part_name")
        if name_col and isinstance(payload, dict):
            entity_name = str(payload.get(name_col) or "").strip() or None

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
                company_id=company.id,
                metadata={
                    "company_id": company.id,
                    "source_id": source_id,
                    "dataset_type": effective_dtype,
                    "uploaded": True,
                    "file_type": file_type,
                },
            )
        )

    db.add_all(db_records)
    db.flush()

    typed_rows_written = 0
    if norm_dtype in VALID_DATASET_TYPES and normalized_rows:
        typed_rows_written = _persist_typed_rows(
            db=db,
            company=company,
            source_id=source_id,
            filename=safe_name,
            dataset_type=norm_dtype,
            normalized_rows=normalized_rows,
        )

    # For PDFs: extract candidate values strictly as pending human-reviewed suggestions
    pdf_suggestions_created = 0
    if file_type == "pdf":
        for sug in extract_pdf_suggestions(records):
            db.add(
                PdfExtractedSuggestion(
                    company_id=company.id,
                    source_id=source_id,
                    filename=safe_name,
                    page_ref=sug["page_ref"],
                    target_dataset=sug["target_dataset"],
                    field_name=sug["field_name"],
                    suggested_value=sug["suggested_value"],
                    excerpt=sug["excerpt"],
                    currency=sug["currency"],
                    period=sug["period"],
                    status="pending",
                )
            )
            pdf_suggestions_created += 1

    db.commit()

    # Upsert chunks into hybrid retriever tagged with company_id
    vectors_indexed = 0
    if chunks_to_index:
        try:
            default_retriever.insert_chunks(chunks_to_index)
            vectors_indexed = len(chunks_to_index)
        except Exception:
            vectors_indexed = 0

    # Sync graph (Demo workspace preserves legacy patching; real workspaces build from typed tables in Step 4)
    nodes_added = 0
    edges_added = 0
    if company.is_demo:
        engine = get_graph_engine()
        doc_node_id = f"DOC-UP-{source_id[:8].upper()}"
        if doc_node_id not in engine._nodes:
            engine.add_node(
                GraphNode(
                    id=doc_node_id,
                    canonical_id=doc_node_id,
                    node_type=NodeType.DOCUMENT,
                    name=safe_name,
                    attributes={"source_id": source_id, "file_type": file_type, "records": len(records), "uploaded": True},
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
            chunk_id = f"{company.id}-{source_id}-{rec['record_index']}"

            supp_id_col = mapping.get("supplier_id")
            supp_name_col = mapping.get("supplier_name") or mapping.get("name")
            region_col = mapping.get("region") or mapping.get("country")
            revenue_col = mapping.get("revenue") or mapping.get("annual_spend")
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
                            attributes={"source_id": source_id, "uploaded": True, "value_usd": raw_rev, "risk_score": raw_risk},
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
    else:
        nodes_added = typed_rows_written

    record_audit_event(
        db,
        user,
        action="data_source.ingested",
        target_type="data_source",
        target_id=source_id,
        details={
            "company_id": company.id,
            "dataset_type": effective_dtype,
            "filename": safe_name,
            "file_type": file_type,
            "records_ingested": len(db_records),
            "typed_rows_written": typed_rows_written,
            "pdf_suggestions_created": pdf_suggestions_created,
        },
    )

    return {
        "source_id": source_id,
        "company_id": company.id,
        "dataset_type": effective_dtype,
        "filename": safe_name,
        "file_type": file_type,
        "sha256_hash": sha256,
        "duplicate_detected": duplicate is not None,
        "records_ingested": len(db_records),
        "typed_rows_written": typed_rows_written,
        "pdf_suggestions_created": pdf_suggestions_created,
        "vectors_indexed": vectors_indexed,
        "graph_nodes_added": nodes_added,
        "graph_edges_added": edges_added,
        "skipped_rows": skipped_rows,
        "entity_mapping": mapping,
        "validation_summary": validation_summary,
        "status": "ingested",
    }


@router.get("")
def list_data_sources(
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """List uploaded & ingested data sources scoped to the active company workspace."""
    rows = (
        db.query(UploadedDataSource)
        .filter(UploadedDataSource.company_id == company.id)
        .order_by(UploadedDataSource.created_at.desc())
        .all()
    )
    return [_source_to_dict(r) for r in rows]


# ---------------------------------------------------------------------------
# PDF Extracted Value Suggestions (Human Confirmation Workflow)
# ---------------------------------------------------------------------------

class SuggestionConfirmRequest(BaseModel):
    value: Optional[str] = None
    period: Optional[str] = None
    currency: Optional[str] = None


def _suggestion_to_dict(s: PdfExtractedSuggestion) -> Dict[str, Any]:
    return {
        "id": s.id,
        "company_id": s.company_id,
        "source_id": s.source_id,
        "filename": s.filename,
        "page_ref": s.page_ref,
        "target_dataset": s.target_dataset,
        "field_name": s.field_name,
        "suggested_value": s.suggested_value,
        "excerpt": s.excerpt,
        "currency": s.currency,
        "period": s.period,
        "status": s.status,
        "reviewed_by": s.reviewed_by,
        "reviewed_at": s.reviewed_at.isoformat() if s.reviewed_at else None,
        "created_at": s.created_at.isoformat() if s.created_at else "",
    }


@router.get("/suggestions")
def list_pdf_suggestions(
    status: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """List PDF-extracted value suggestions for the active company workspace."""
    q = db.query(PdfExtractedSuggestion).filter(PdfExtractedSuggestion.company_id == company.id)
    if status:
        q = q.filter(PdfExtractedSuggestion.status == status.lower())
    rows = q.order_by(PdfExtractedSuggestion.created_at.desc()).all()
    return [_suggestion_to_dict(r) for r in rows]


@router.post("/suggestions/{suggestion_id}/confirm")
def confirm_pdf_suggestion(
    suggestion_id: str,
    payload: SuggestionConfirmRequest = Body(default=SuggestionConfirmRequest()),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    company: Company = Depends(get_active_company_for_write),
):
    """Confirm a PDF-extracted suggestion (optionally edited) and commit it to the typed company table."""
    sug = (
        db.query(PdfExtractedSuggestion)
        .filter(PdfExtractedSuggestion.id == suggestion_id, PdfExtractedSuggestion.company_id == company.id)
        .first()
    )
    if not sug:
        raise HTTPException(status_code=404, detail="Suggestion not found in this company workspace.")
    if sug.status != "pending":
        raise HTTPException(status_code=409, detail=f"Suggestion already {sug.status}.")

    raw_val = payload.value if payload.value is not None else sug.suggested_value
    num_val = _to_float(raw_val)
    if num_val is None:
        raise HTTPException(status_code=422, detail=f"Value '{raw_val}' is not a valid number.")

    period = (payload.period or sug.period or f"PDF-{datetime.now(timezone.utc).strftime('%Y-%m')}").strip()
    currency = (payload.currency or sug.currency or company.default_currency).strip().upper()

    if sug.target_dataset == "financials":
        allowed_fields = {
            "revenue", "cogs", "gross_profit", "operating_expenses", "operating_income",
            "net_income", "cash_and_equivalents", "marketable_securities", "accounts_receivable",
            "inventory", "current_assets", "total_assets", "accounts_payable", "short_term_debt",
            "current_liabilities", "long_term_debt", "total_debt", "total_liabilities",
            "total_equity", "retained_earnings", "operating_cash_flow", "market_value_equity",
        }
        if sug.field_name not in allowed_fields:
            raise HTTPException(status_code=422, detail=f"Unsupported financial field '{sug.field_name}'.")
        fin = (
            db.query(CompanyFinancial)
            .filter(CompanyFinancial.company_id == company.id, CompanyFinancial.period == period)
            .first()
        )
        if not fin:
            fin = CompanyFinancial(
                company_id=company.id,
                entity_name=company.name,
                period=period,
                currency=currency,
                source_id=sug.source_id,
                source_filename=sug.filename,
                source_row=sug.page_ref,
            )
            db.add(fin)
        setattr(fin, sug.field_name, num_val)
        fin.source_id = sug.source_id
        fin.source_filename = sug.filename
        fin.source_row = sug.page_ref
        if not fin.currency:
            fin.currency = currency

    sug.suggested_value = str(num_val)
    sug.period = period
    sug.currency = currency
    sug.status = "confirmed"
    sug.reviewed_by = user.email
    sug.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sug)

    record_audit_event(
        db,
        user,
        action="pdf_suggestion.confirmed",
        target_type="pdf_suggestion",
        target_id=sug.id,
        details={"company_id": company.id, "field": sug.field_name, "value": num_val, "period": period},
    )
    return _suggestion_to_dict(sug)


@router.post("/suggestions/{suggestion_id}/reject")
def reject_pdf_suggestion(
    suggestion_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    company: Company = Depends(get_active_company_for_write),
):
    """Reject a PDF-extracted suggestion so it never enters company calculations."""
    sug = (
        db.query(PdfExtractedSuggestion)
        .filter(PdfExtractedSuggestion.id == suggestion_id, PdfExtractedSuggestion.company_id == company.id)
        .first()
    )
    if not sug:
        raise HTTPException(status_code=404, detail="Suggestion not found in this company workspace.")
    sug.status = "rejected"
    sug.reviewed_by = user.email
    sug.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(sug)
    return _suggestion_to_dict(sug)


@router.get("/{source_id}/records")
def get_data_source_records(
    source_id: str,
    page_or_row: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    company: Company = Depends(get_active_company),
):
    """Fetch parsed records for an uploaded source within the active company workspace."""
    src = (
        db.query(UploadedDataSource)
        .filter(UploadedDataSource.id == source_id, UploadedDataSource.company_id == company.id)
        .first()
    )
    if not src:
        raise HTTPException(status_code=404, detail="Data source not found.")

    q = db.query(UploadedDataRecord).filter(UploadedDataRecord.source_id == source_id)
    if page_or_row:
        q = q.filter(UploadedDataRecord.page_or_row == page_or_row)
    total = q.count()
    items = q.order_by(UploadedDataRecord.record_index.asc()).offset(offset).limit(limit).all()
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
    user: User = Depends(get_current_user),
    company: Company = Depends(get_active_company_for_write),
):
    """Delete an uploaded data source, its typed company rows, SQL records, vector chunks, and exclusively owned graph entities."""
    src = (
        db.query(UploadedDataSource)
        .filter(UploadedDataSource.id == source_id, UploadedDataSource.company_id == company.id)
        .first()
    )
    if not src:
        raise HTTPException(status_code=404, detail="Data source not found.")

    # Remove typed rows imported solely from this source
    for model in (CompanySupplier, CompanyInventory, CompanyFinancial, CompanySupplyLink):
        db.query(model).filter(model.company_id == company.id, model.source_id == source_id).delete(synchronize_session=False)

    db.delete(src)
    db.commit()

    vectors_removed = len(default_retriever._doc_index.get(source_id, []))
    default_retriever.delete_document(source_id)

    nodes_removed = 0
    edges_removed = 0
    if company.is_demo:
        engine = get_graph_engine()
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
                engine.add_node(node.model_copy(update={"source_ids": remaining}))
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
        details={"company_id": company.id, "filename": src.filename, "vectors_removed": vectors_removed},
    )

    return {
        "message": f"Deleted data source '{src.filename}'.",
        "source_id": source_id,
        "vectors_removed": vectors_removed,
        "graph_nodes_removed": nodes_removed,
        "graph_edges_removed": edges_removed,
    }
