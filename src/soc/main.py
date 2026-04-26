from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from soc.config import get_settings
from soc.logging import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings)

    app = FastAPI(title="Secure Agent Operations Console", version="0.1.0")

    @app.get("/api/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    # Mount the built frontend bundle if present (production / docker only)
    bundle_dir = settings.project_root / "frontend_dist"
    if bundle_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(bundle_dir), html=True), name="frontend")

    return app


app = create_app()
