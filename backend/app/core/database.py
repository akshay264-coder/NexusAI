from pathlib import Path
from typing import Generator
from sqlalchemy import create_engine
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


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
