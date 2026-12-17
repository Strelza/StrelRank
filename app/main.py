"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from py_compile import main

from fastapi import FastAPI

from app.core.database import init_db
from app.api.v1.router import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database tables on startup."""
    await init_db()
    yield


app = FastAPI(
    title="BOQ Pricebook & Costing Service",
    version="1.0.0",
    description="Backend technical assessment module for SOR Pricebook import and BOQ costing.",
    lifespan=lifespan,
)

app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
async def health_check() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}


# TODO: Import and mount your v1 API router here, e.g.:
from app.api.v1.router import api_router
app.include_router(api_router, prefix="/api/v1")
if main == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)