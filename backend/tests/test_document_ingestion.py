import io
import pytest
from fpdf import FPDF
from backend.app.rag.ingestion import DocumentIngestionPipeline, compute_sha256


@pytest.fixture
def pipeline():
    return DocumentIngestionPipeline(chunk_size=300, chunk_overlap=30)


def test_csv_ingestion_and_table_preservation(pipeline):
    csv_content = (
        "supplier_id,name,country,annual_spend_usd\n"
        "SUP-001,Pacific Silicon Foundry,Taiwan,42500000\n"
        "SUP-002,Kyoto Precision Optics,Japan,18200000\n"
    ).encode("utf-8")

    meta, chunks = pipeline.process_file("suppliers.csv", csv_content)

    assert meta.file_type == "CSV"
    assert meta.document_class == "SUPPLIER_CONTRACT"
    assert meta.total_chunks >= 2
    assert meta.total_pages_or_rows == 2

    # Verify numerical tabular structure is preserved
    assert "Row 2" in chunks[0].page_or_row
    assert "Pacific Silicon Foundry" in chunks[0].text
    assert "42500000" in chunks[0].text
    assert "Taiwan" in chunks[0].entities_mentioned


def test_json_ingestion(pipeline):
    json_data = b'{"financial_summary": {"revenue": 155000000, "current_ratio": 2.68, "entity": "Apex Global Technologies"}}'

    meta, chunks = pipeline.process_file("10q_financials.json", json_data)

    assert meta.file_type == "JSON"
    assert meta.document_class == "FINANCIAL_STATEMENT"
    assert len(chunks) >= 1
    assert "155000000" in chunks[0].text
    assert "Apex Global Technologies" in chunks[0].entities_mentioned


def test_txt_ingestion_and_chunking(pipeline):
    txt_content = (
        "Apex Global Technologies Risk Report.\n\n"
        "Pacific Silicon Foundry operates in Taiwan and supplies 5nm Edge AI Microcontrollers. "
        "The current working capital buffer is adequate, but single-source dependency introduces vulnerability."
    ).encode("utf-8")

    meta, chunks = pipeline.process_file("risk_report.txt", txt_content)

    assert meta.file_type == "TXT"
    assert len(chunks) >= 2
    assert any("Pacific Silicon Foundry" in c.text for c in chunks)
    assert any("Section 1" in c.page_or_row for c in chunks)
    assert any("Section 2" in c.page_or_row for c in chunks)


def test_pdf_ingestion(pipeline):
    # Generate synthetic PDF using fpdf2
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", size=12)
    pdf.cell(text="Quarterly Financial Statement for Apex Global Technologies.")
    pdf.ln(10)
    pdf.cell(text="Operating cash flow reached $21,200,000 for the period.")

    pdf.add_page()
    pdf.cell(text="Page 2: Supplier Risk Evaluation for Pacific Silicon Foundry in Taiwan.")
    pdf_bytes = bytes(pdf.output())

    meta, chunks = pipeline.process_file("financial_filing.pdf", pdf_bytes)

    assert meta.file_type == "PDF"
    assert meta.document_class == "FINANCIAL_STATEMENT"
    assert len(chunks) >= 2

    # Check page preservation
    pages = [c.page_or_row for c in chunks]
    assert any("Page 1" in p for p in pages)
    assert any("Page 2" in p for p in pages)


def test_validation_errors(pipeline):
    # 1. Unsupported extension
    with pytest.raises(ValueError, match="Unsupported file format"):
        pipeline.process_file("malicious.exe", b"binary content")

    # 2. Empty file
    with pytest.raises(ValueError, match="File content is empty"):
        pipeline.process_file("empty.txt", b"   ")

    # 3. Size limit exceeded
    oversized = b"a" * (26 * 1024 * 1024)
    with pytest.raises(ValueError, match="File exceeds maximum allowed size"):
        pipeline.process_file("oversized.txt", oversized)


def test_duplicate_detection(pipeline):
    data = b"Some unique report content"
    hash1 = compute_sha256(data)
    hash2 = compute_sha256(data)
    assert hash1 == hash2
    assert len(hash1) == 64
