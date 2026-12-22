from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    PROJECT_NAME: str = "NexusAI"
    VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Database
    DATABASE_URL: str = "sqlite:///./nexusai.db"

    # Execution & LLM Mode
    NEXUS_DEMO_MODE: bool = True
    LLM_MODE: str = "demo"  # demo | ollama | cloud
    DEFAULT_LLM_PROVIDER: str = "demo"  # demo | ollama | gemini | openai | groq | anthropic
    ALLOW_LIVE_FALLBACK_TO_DEMO: bool = False

    # Local Ollama Configuration
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:1.5b"

    # Cloud LLM Configuration (Optional)
    CLOUD_PROVIDER: str = "gemini"  # gemini | openai | groq | anthropic
    CLOUD_MODEL: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    LLM_TIMEOUT_SECONDS: float = 30.0
    LLM_MAX_RETRIES: int = 2

    # Vector Storage (Qdrant)
    QDRANT_URL: Optional[str] = None
    QDRANT_API_KEY: Optional[str] = None

    # Graph Storage (Neo4j)
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USERNAME: str = "neo4j"
    NEO4J_PASSWORD: str = "password"
    USE_IN_MEMORY_GRAPH: bool = True

    # Security & Auth
    SECRET_KEY: str = "nexusai-development-secret-key-32-chars-min-length"
    JWT_SECRET: Optional[str] = None  # Optional alias; overrides SECRET_KEY if set in env
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    COOKIE_SECURE: bool = False
    CORS_ORIGINS: Optional[str] = None  # Comma-separated origins (e.g. https://app.vercel.app,http://localhost:3000)
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:5173",
    ]
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = 240
    MAX_REQUEST_SIZE_BYTES: int = 26 * 1024 * 1024
    UPLOAD_STORAGE_DIR: str = "data/uploads"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )


settings = Settings()
if settings.JWT_SECRET and settings.SECRET_KEY.startswith(("nexusai-development", "replace-with")):
    settings.SECRET_KEY = settings.JWT_SECRET
