from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from soc.api.audit import router as audit_router
from soc.api.reviews import router as reviews_router
from soc.api.tasks import router as tasks_router
from soc.config import get_settings
from soc.identity.routes import router as identity_router
from soc.logging import configure_logging
from soc.store.db import init_db, make_engine, make_session_factory, session_scope
from soc.store.seed import seed_all
from soc.worker import TaskWorker


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings)
    engine = make_engine(settings)
    init_db(engine)
    factory = make_session_factory(engine)
    with session_scope(factory) as db:
        seed_all(db, settings)
    worker = TaskWorker()
    await worker.start()
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = factory
    app.state.worker = worker
    try:
        yield
    finally:
        await worker.stop()


def create_app() -> FastAPI:
    app = FastAPI(title="Secure Agent Operations Console", version="0.1.0", lifespan=lifespan)
    app.include_router(identity_router)
    app.include_router(tasks_router)
    app.include_router(reviews_router)
    app.include_router(audit_router)

    @app.get("/api/health")
    async def health() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    settings = get_settings()
    bundle_dir = settings.project_root / "frontend_dist"
    if bundle_dir.is_dir():
        app.mount("/", StaticFiles(directory=str(bundle_dir), html=True), name="frontend")

    return app


app = create_app()
