from pathlib import Path
from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.models.investigation import DocumentRecord, EvidenceItem, User
from backend.app.rag.ingestion import DocumentIngestionPipeline
from backend.app.rag.retriever import default_retriever
from backend.app.schemas.rag import (
    DocumentMetadata,
    DocumentUploadResponse,
    EvidenceSearchResult,
    RetrievalQuery,
)
from backend.app.security.auth import UserRole, require_roles

router = APIRouter(prefix="", tags=["RAG & Document Intelligence"])

# In-memory cache synced with SQLAlchemy DocumentRecord persistence
DOCUMENT_STORE: dict[str, DocumentMetadata] = {}
pipeline = DocumentIngestionPipeline()


def _to_metadata(rec: DocumentRecord) -> DocumentMetadata:
    return DocumentMetadata(
        doc_id=rec.id,
        filename=rec.original_filename,
        file_type=rec.file_type,
        file_size_bytes=rec.file_size_bytes,
        content_hash=rec.content_hash,
        total_chunks=rec.total_chunks,
        total_pages_or_rows=rec.total_pages_or_rows,
        status=rec.status,
        entity_association=rec.entity_association,
        document_class=rec.document_class,
        created_at=rec.created_at.isoformat() if rec.created_at else "",
    )


@router.post("/documents/upload", response_model=DocumentUploadResponse)
def upload_document(
    file: UploadFile = File(...),
    entity_association: Optional[str] = Form("Apex Global Technologies"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST)),
):
    """Upload, validate, safely store, and parse financial statements, contracts, or CSV/JSON/PDF/TXT documents."""
    content = file.file.read()
    try:
        metadata, chunks = pipeline.process_file(
            filename=file.filename or "uploaded_document",
            content=content,
            entity_association=entity_association,
        )

        # Safe internal UUID filename; never store or expose raw filesystem paths
        ext = Path(metadata.filename).suffix.lower()
        safe_storage_name = f"{uuid.uuid4()}{ext}"
        storage_dir = Path(settings.UPLOAD_STORAGE_DIR)
        storage_dir.mkdir(parents=True, exist_ok=True)
        (storage_dir / safe_storage_name).write_bytes(content)

        DOCUMENT_STORE[metadata.doc_id] = metadata
        default_retriever.insert_chunks(chunks)

        if hasattr(db, "add"):
            db_rec = DocumentRecord(
                id=metadata.doc_id,
                original_filename=metadata.filename,
                safe_storage_name=safe_storage_name,
                file_type=metadata.file_type,
                file_size_bytes=metadata.file_size_bytes,
                content_hash=metadata.content_hash,
                total_chunks=len(chunks),
                total_pages_or_rows=metadata.total_pages_or_rows,
                status="PROCESSED",
                entity_association=entity_association,
                document_class=metadata.document_class,
            )
            db.add(db_rec)
            db.commit()

        sample = chunks[0].text if chunks else None
        return DocumentUploadResponse(
            doc_id=metadata.doc_id,
            filename=metadata.filename,
            file_type=metadata.file_type,
            content_hash=metadata.content_hash,
            total_chunks=len(chunks),
            status="PROCESSED",
            sample_chunk=sample,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Document processing failed: {str(e)}")


@router.get("/documents", response_model=List[DocumentMetadata])
def list_documents(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve metadata for all ingested documents from persistent storage."""
    if hasattr(db, "query"):
        recs = db.query(DocumentRecord).order_by(DocumentRecord.created_at.desc()).all()
        if recs:
            return [_to_metadata(r) for r in recs]
    return list(DOCUMENT_STORE.values())


@router.get("/documents/{id}", response_model=DocumentMetadata)
def get_document(
    id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve metadata for a specific document."""
    if hasattr(db, "query"):
        rec = db.query(DocumentRecord).filter(DocumentRecord.id == id).first()
        if rec:
            return _to_metadata(rec)
    if id not in DOCUMENT_STORE:
        raise HTTPException(status_code=404, detail="Document not found")
    return DOCUMENT_STORE[id]


@router.get("/documents/{id}/status")
def get_document_status(
    id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Check processing status and chunk statistics for a document."""
    doc = None
    if hasattr(db, "query"):
        rec = db.query(DocumentRecord).filter(DocumentRecord.id == id).first()
        if rec:
            doc = _to_metadata(rec)
    if doc is None:
        if id not in DOCUMENT_STORE:
            raise HTTPException(status_code=404, detail="Document not found")
        doc = DOCUMENT_STORE[id]
    return {
        "doc_id": doc.doc_id,
        "status": doc.status,
        "total_chunks": doc.total_chunks,
        "file_size_bytes": doc.file_size_bytes,
    }


@router.delete("/documents/{id}")
def delete_document(
    id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
):
    """ADMIN-only: Delete a document, its stored payload, and purge its vector chunks."""
    found = id in DOCUMENT_STORE
    if hasattr(db, "query"):
        rec = db.query(DocumentRecord).filter(DocumentRecord.id == id).first()
        if rec:
            found = True
            stored_path = Path(settings.UPLOAD_STORAGE_DIR) / rec.safe_storage_name
            if stored_path.exists():
                stored_path.unlink(missing_ok=True)
            db.delete(rec)
            db.commit()

    if not found:
        raise HTTPException(status_code=404, detail="Document not found")

    DOCUMENT_STORE.pop(id, None)
    default_retriever.delete_document(id)
    return {"message": f"Document {id} deleted successfully."}


@router.post("/retrieval/search", response_model=List[EvidenceSearchResult])
def search_evidence(
    query: RetrievalQuery,
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Execute hybrid semantic and keyword retrieval against the knowledge corpus."""
    return default_retriever.search(query)


@router.get("/evidence/{investigation_id}")
def get_investigation_evidence(
    investigation_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.ANALYST, UserRole.VIEWER)),
):
    """Retrieve all evidence citations associated with an investigation."""
    evidence_items = db.query(EvidenceItem).filter(EvidenceItem.investigation_id == investigation_id).all()
    return [
        {
            "id": e.id,
            "investigation_id": e.investigation_id,
            "source_type": e.source_type,
            "source_name": e.source_name,
            "page_or_row": e.page_or_row,
            "extracted_text": e.extracted_text,
            "entity_associated": e.entity_associated,
            "verification_status": e.verification_status,
            "confidence_score": e.confidence_score,
        }
        for e in evidence_items
    ]
