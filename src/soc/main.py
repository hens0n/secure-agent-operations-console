from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from soc.config import get_settings
from soc.logging import configure_logging


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings)

    app = FastAPI(title="Secure Agent Operations Console", version="0.1.0")

    @app.get("/api/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    return app


app = create_app()
