from pathlib import Path
from backend.app.rag.ingestion import DocumentIngestionPipeline
from backend.app.rag.retriever import default_retriever

SYNTHETIC_DIR = Path("datasets/synthetic")


def populate_default_corpus():
    """Ingest synthetic enterprise CSVs and JSON files into the global hybrid vector retriever."""
    pipeline = DocumentIngestionPipeline(chunk_size=400, chunk_overlap=40)

    files_to_index = [
        "financial_statements.csv",
        "suppliers.csv",
        "inventory_operations.csv",
        "disruption_scenarios.json",
    ]

    for fname in files_to_index:
        fpath = SYNTHETIC_DIR / fname
        if fpath.exists():
            with open(fpath, "rb") as f:
                content = f.read()
            try:
                meta, chunks = pipeline.process_file(fname, content, entity_association="Apex Global Technologies")
                default_retriever.insert_chunks(chunks)
            except Exception as e:
                print(f"Warning: Failed to index {fname}: {e}")


# Initialize default corpus
populate_default_corpus()
