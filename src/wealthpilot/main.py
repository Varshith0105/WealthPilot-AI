"""FastAPI application entrypoint for WealthPilot AI."""

from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware

from wealthpilot import __version__
from wealthpilot.api.routes import router as api_router
from wealthpilot.config import get_settings
from wealthpilot.database.seed import seed_database
from wealthpilot.database.session import SessionLocal, init_db
from wealthpilot.logging_config import configure_logging


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    os.makedirs("data", exist_ok=True)
    init_db()
    db = SessionLocal()
    try:
        seed_database(db, seed=settings.default_seed)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="WealthPilot AI API",
        description="Autonomous Multi-Agent Portfolio Management & Compliance System",
        version=__version__,
        lifespan=lifespan,
    )
    app.add_middleware(GZipMiddleware, minimum_size=500)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(api_router)

    @app.get("/health", tags=["System"])
    def root_health() -> dict:
        """Lightweight liveness probe requiring no DB or LLM calls."""
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": __version__,
        }

    return app


app = create_app()
