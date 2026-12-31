from pathlib import Path
from typing import Generator
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from backend.app.core.config import settings

db_url = settings.DATABASE_URL
# If an async sqlite prefix was passed by mistake in env, normalize it
if "sqlite+aiosqlite" in db_url:
    db_url = db_url.replace("sqlite+aiosqlite", "sqlite")

# Ensure local SQLite parent directory exists before engine initialization (e.g. ./data/nexusai.db)
if db_url.startswith("sqlite:///") and ":memory:" not in db_url:
    sqlite_path = Path(db_url.removeprefix("sqlite:///"))
    if sqlite_path.parent and str(sqlite_path.parent) not in {".", ""}:
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    db_url,
    echo=False,
    connect_args={"check_same_thread": False} if "sqlite" in db_url else {},
)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_sqlite_compat_columns() -> None:
    """Idempotently add newly introduced nullable columns on pre-existing SQLite DBs."""
    if not str(engine.url).startswith("sqlite"):
        return
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    additions = [
        ("investigations", "company_id", "VARCHAR(36)"),
        ("documents", "company_id", "VARCHAR(36)"),
        ("uploaded_data_sources", "company_id", "VARCHAR(36)"),
        ("uploaded_data_sources", "dataset_type", "VARCHAR(32)"),
        ("uploaded_data_sources", "validation_summary", "JSON"),
        ("synthesis_runs", "company_id", "VARCHAR(36)"),
        ("scenario_snapshots", "company_id", "VARCHAR(36)"),
        ("audit_logs", "company_id", "VARCHAR(36)"),
    ]
    with engine.begin() as conn:
        for table, col_name, col_type in additions:
            if table in tables:
                existing = {c["name"] for c in inspector.get_columns(table)}
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type}"))


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_compat_columns()
