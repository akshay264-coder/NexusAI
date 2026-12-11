import hashlib
import io
import csv
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional

import pypdf
from backend.app.schemas.rag import DocumentMetadata, DocumentChunk

MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB
SUPPORTED_EXTENSIONS = {".pdf", ".csv", ".json", ".txt", ".md"}

# Financial & Supply Chain Recognized Terms
KNOWN_ENTITIES = [
    "Apex Global Technologies",
    "Pacific Silicon Foundry",
    "Kyoto Precision Optics",
    "Shenzhen High-Density PCB Ltd",
    "Rheinland Advanced Polymers",
    "Dongguan Lithium Cell Co",
    "Nordic Clean Packaging",
    "Taiwan",
    "China",
    "Japan",
    "Germany",
    "Sweden",
    "United States",
    "Microcontroller",
    "Battery Pack",
    "Vapor Chamber",
    "Current Ratio",
    "Altman Z-Score",
    "Working Capital",
    "Herfindahl-Hirschman Index",
    "Days of Supply",
    "Debt Covenant",
]


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def extract_entities(text: str) -> List[str]:
    """Identify recognized corporate entities and financial/supply-chain terminology in text."""
    found = []
    text_lower = text.lower()
    for ent in KNOWN_ENTITIES:
        if ent.lower() in text_lower:
            found.append(ent)
    return found


def classify_document(filename: str, sample_text: str) -> str:
    """Classify document domain based on filename and lexical content."""
    combined = f"{filename} {sample_text}".lower()
    if any(k in combined for k in ["10-k", "10-q", "balance sheet", "income statement", "cash flow", "ebitda", "financial"]):
        return "FINANCIAL_STATEMENT"
    if any(k in combined for k in ["supplier", "procurement", "vendor", "po-", "purchase order", "contract"]):
        return "SUPPLIER_CONTRACT"
    if any(k in combined for k in ["inventory", "warehouse", "logistics", "wms", "freight", "stockpile"]):
        return "LOGISTICS_REPORT"
    if any(k in combined for k in ["tariff", "comtrade", "customs", "export", "import", "trade"]):
        return "TRADE_DATA"
    return "RISK_REPORT"


class DocumentIngestionPipeline:
    """Robust document ingestion and semantic processing pipeline for PDF, CSV, JSON, and TXT files."""

    def __init__(self, chunk_size: int = 500, chunk_overlap: int = 50):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def sanitize_filename(self, filename: str) -> str:
        """Prevent path traversal and control-character injection in uploaded filenames."""
        if not filename or "\x00" in filename:
            raise ValueError("Invalid filename.")
        if ".." in filename or "/" in filename or "\\" in filename:
            # Strip directory components strictly if relative path separators are attempted
            clean = Path(filename.replace("\\", "/")).name
            if not clean or clean in {".", ".."}:
                raise ValueError("Path traversal attempt detected in filename.")
            return re.sub(r"[^A-Za-z0-9._-]", "_", clean)
        return re.sub(r"[^A-Za-z0-9._-]", "_", filename.strip())

    def validate_file(self, filename: str, content: bytes) -> None:
        """Validate filename safety, file size, extension, and actual byte format."""
        safe_name = self.sanitize_filename(filename)
        ext = Path(safe_name).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported file format '{ext}'. Supported: {', '.join(SUPPORTED_EXTENSIONS)}")

        if len(content) > MAX_FILE_SIZE_BYTES:
            raise ValueError(f"File exceeds maximum allowed size of {MAX_FILE_SIZE_BYTES / (1024 * 1024)} MB")

        if len(content.strip()) == 0:
            raise ValueError("File content is empty.")

        # Verify actual file content signature matches declared extension
        if ext == ".pdf":
            if not content.lstrip().startswith(b"%PDF-"):
                raise ValueError("File extension is .pdf but content lacks valid %PDF- signature.")
        elif ext == ".json":
            try:
                json.loads(content.decode("utf-8"))
            except Exception:
                raise ValueError("File extension is .json but content is not valid UTF-8 JSON.")
        else:
            if b"\x00" in content:
                raise ValueError("Binary null bytes detected inside text/CSV document.")

    def process_file(
        self,
        filename: str,
        content: bytes,
        entity_association: Optional[str] = "Apex Global Technologies",
    ) -> Tuple[DocumentMetadata, List[DocumentChunk]]:
        """Ingest, validate, extract, and chunk document, returning metadata and chunks."""
        self.validate_file(filename, content)
        filename = self.sanitize_filename(filename)
        doc_id = str(uuid.uuid4())
        content_hash = compute_sha256(content)
        ext = Path(filename).suffix.lower()

        # 1. Extract raw passages based on file type
        passages: List[Dict[str, Any]] = []
        if ext == ".pdf":
            passages = self._extract_pdf(content)
        elif ext == ".csv":
            passages = self._extract_csv(content)
        elif ext == ".json":
            passages = self._extract_json(content)
        else:
            passages = self._extract_txt(content)

        # 2. Document classification and entity extraction
        sample_text = " ".join([p["text"] for p in passages[:3]])
        doc_class = classify_document(filename, sample_text)

        # 3. Semantic chunking
        chunks: List[DocumentChunk] = []
        chunk_idx = 0

        for p in passages:
            raw_text = p["text"].strip()
            page_or_row = p["page_or_row"]
            if not raw_text:
                continue

            # Tabular passages are kept atomic if under 1.5x chunk size to preserve table numbers
            if p.get("is_table", False) and len(raw_text) <= self.chunk_size * 1.5:
                sub_chunks = [raw_text]
            else:
                sub_chunks = self._chunk_text(raw_text)

            for sc in sub_chunks:
                entities = extract_entities(sc)
                chunk = DocumentChunk(
                    chunk_id=f"{doc_id}-{chunk_idx}",
                    doc_id=doc_id,
                    filename=filename,
                    chunk_index=chunk_idx,
                    text=sc,
                    page_or_row=page_or_row,
                    source_type=doc_class,
                    entity_associated=entity_association,
                    entities_mentioned=entities,
                    metadata={"doc_class": doc_class, "is_table": p.get("is_table", False)},
                )
                chunks.append(chunk)
                chunk_idx += 1

        metadata = DocumentMetadata(
            doc_id=doc_id,
            filename=filename,
            file_type=ext.lstrip(".").upper(),
            file_size_bytes=len(content),
            content_hash=content_hash,
            total_chunks=len(chunks),
            total_pages_or_rows=len(passages),
            status="PROCESSED",
            entity_association=entity_association,
            document_class=doc_class,
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        return metadata, chunks

    def _extract_pdf(self, content: bytes) -> List[Dict[str, Any]]:
        passages = []
        stream = io.BytesIO(content)
        reader = pypdf.PdfReader(stream)
        for page_idx, page in enumerate(reader.pages):
            text = page.extract_text() or ""
            if text.strip():
                passages.append({
                    "text": text,
                    "page_or_row": f"Page {page_idx + 1}",
                    "is_table": False,
                })
        return passages

    def _extract_csv(self, content: bytes) -> List[Dict[str, Any]]:
        passages = []
        stream = io.StringIO(content.decode("utf-8", errors="replace"))
        reader = csv.DictReader(stream)
        headers = reader.fieldnames or []

        for row_idx, row in enumerate(reader, start=2):  # Row 1 is header
            # Format row as structured key-value line to preserve numerical tabular integrity
            formatted_cells = [f"{k}: {v}" for k, v in row.items() if v]
            row_text = " | ".join(formatted_cells)
            passages.append({
                "text": row_text,
                "page_or_row": f"Row {row_idx}",
                "is_table": True,
            })
        return passages

    def _extract_json(self, content: bytes) -> List[Dict[str, Any]]:
        passages = []
        data = json.loads(content.decode("utf-8", errors="replace"))

        if isinstance(data, list):
            for idx, item in enumerate(data):
                passages.append({
                    "text": json.dumps(item, indent=2),
                    "page_or_row": f"Item {idx + 1}",
                    "is_table": isinstance(item, dict),
                })
        elif isinstance(data, dict):
            for key, val in data.items():
                passages.append({
                    "text": f"{key}: {json.dumps(val, indent=2) if isinstance(val, (dict, list)) else val}",
                    "page_or_row": f"Key: {key}",
                    "is_table": isinstance(val, (dict, list)),
                })
        return passages

    def _extract_txt(self, content: bytes) -> List[Dict[str, Any]]:
        passages = []
        text = content.decode("utf-8", errors="replace")
        paragraphs = re.split(r"\n\s*\n", text)
        for idx, para in enumerate(paragraphs):
            clean_para = para.strip()
            if clean_para:
                passages.append({
                    "text": clean_para,
                    "page_or_row": f"Section {idx + 1}",
                    "is_table": False,
                })
        return passages

    def _chunk_text(self, text: str) -> List[str]:
        if len(text) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0
        while start < len(text):
            end = start + self.chunk_size
            if end >= len(text):
                chunks.append(text[start:])
                break

            # Try to break at a period, newline, or space
            break_pt = text.rfind(". ", start, end)
            if break_pt == -1 or break_pt < start + (self.chunk_size // 2):
                break_pt = text.rfind("\n", start, end)
            if break_pt == -1 or break_pt < start + (self.chunk_size // 2):
                break_pt = text.rfind(" ", start, end)

            if break_pt != -1 and break_pt > start:
                chunks.append(text[start:break_pt + 1].strip())
                start = break_pt + 1 - self.chunk_overlap
            else:
                chunks.append(text[start:end].strip())
                start = end - self.chunk_overlap

        return [c for c in chunks if c]
