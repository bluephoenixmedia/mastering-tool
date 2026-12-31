"""FastAPI application factory with lifespan-managed ProcessPoolExecutor and static SPA mount."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from mastering.api.routes import build_router
from mastering.storage import JobStore
from mastering.worker import ExportWorkerPool

_DEFAULT_FRONTEND_DIST = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def create_app(
    data_dir: Path | str = Path("data"),
    static_dir: Path | str | None = None,
    max_workers: int = 2,
) -> FastAPI:
    """Create the local stereo mastering FastAPI application."""
    store = JobStore(data_dir)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        pool = ExportWorkerPool(data_dir=store.data_dir, max_workers=max_workers)
        app.state.store = store
        app.state.worker_pool = pool
        try:
            yield
        finally:
            pool.shutdown(wait=True)

    app = FastAPI(title="Local Stereo Audio Mastering", lifespan=lifespan)
    app.state.store = store
    app.include_router(build_router())

    dist_path = Path(static_dir) if static_dir is not None else _DEFAULT_FRONTEND_DIST
    if dist_path.is_dir():
        app.mount("/", StaticFiles(directory=dist_path, html=True), name="spa")

    return app
