from typing import List, Optional
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.investigation import EvidenceItem
from backend.app.schemas.rag import (
    DocumentMetadata,
    DocumentUploadResponse,
    RetrievalQuery,
    EvidenceSearchResult,
)
from backend.app.rag.ingestion import DocumentIngestionPipeline
from backend.app.rag.retriever import default_retriever

router = APIRouter(prefix="", tags=["RAG & Document Intelligence"])

# In-memory registry of uploaded document metadata
DOCUMENT_STORE: dict[str, DocumentMetadata] = {}
pipeline = DocumentIngestionPipeline()


@router.post("/documents/upload", response_model=DocumentUploadResponse)
def upload_document(
    file: UploadFile = File(...),
    entity_association: Optional[str] = Form("Apex Global Technologies"),
):
    """Upload and parse financial statements, contracts, or CSV/JSON/PDF/TXT documents."""
    content = file.file.read()
    try:
        metadata, chunks = pipeline.process_file(
            filename=file.filename or "uploaded_document",
            content=content,
            entity_association=entity_association,
        )
        DOCUMENT_STORE[metadata.doc_id] = metadata
        default_retriever.insert_chunks(chunks)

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
def list_documents():
    """Retrieve metadata for all ingested documents."""
    return list(DOCUMENT_STORE.values())


@router.get("/documents/{id}", response_model=DocumentMetadata)
def get_document(id: str):
    """Retrieve metadata for a specific document."""
    if id not in DOCUMENT_STORE:
        raise HTTPException(status_code=404, detail="Document not found")
    return DOCUMENT_STORE[id]


@router.get("/documents/{id}/status")
def get_document_status(id: str):
    """Check processing status and chunk statistics for a document."""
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
def delete_document(id: str):
    """Delete a document and purge its vector chunks from the retrieval index."""
    if id not in DOCUMENT_STORE:
        raise HTTPException(status_code=404, detail="Document not found")
    del DOCUMENT_STORE[id]
    default_retriever.delete_document(id)
    return {"message": f"Document {id} deleted successfully."}


@router.post("/retrieval/search", response_model=List[EvidenceSearchResult])
def search_evidence(query: RetrievalQuery):
    """Execute hybrid semantic and keyword retrieval against the knowledge corpus."""
    return default_retriever.search(query)


@router.get("/evidence/{investigation_id}")
def get_investigation_evidence(investigation_id: str, db: Session = Depends(get_db)):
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
