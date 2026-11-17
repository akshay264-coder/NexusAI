from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.core.config import settings
from backend.app.core.database import init_db
from backend.app.api.v1.health import router as health_router
from backend.app.api.v1.analytics import router as analytics_router
from backend.app.api.v1.investigations import router as investigations_router

# Initialize database schema upon application startup
init_db()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Multi-Agent Financial & Supply Chain Risk Intelligence Platform",
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include Routers
app.include_router(health_router, prefix=settings.API_V1_STR, tags=["Health"])
app.include_router(analytics_router, prefix=settings.API_V1_STR, tags=["Deterministic Analytics"])
app.include_router(investigations_router, prefix=settings.API_V1_STR, tags=["Multi-Agent Investigations"])


@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.PROJECT_NAME} API",
        "docs_url": "/docs",
        "version": settings.VERSION,
        "mode": "demo" if settings.NEXUS_DEMO_MODE else "production"
    }
