"""FastAPI application. Run with: uvicorn --factory hisaab.api.app:create_app --reload

Synchronous endpoints run on FastAPI's worker thread pool, so requests to the
same group really do run concurrently; the services handle that (FR-13).

Identity: at M2 the caller is identified by the X-User-Id header. Real
authentication is out of scope for the course; see risk R10.
"""

from __future__ import annotations

import logging
import os
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request

from hisaab.api.errors import install_error_handlers, request_id_var
from hisaab.api.routes import expenses, groups, ledger, reports, users
from hisaab.bootstrap import Container, build_sqlite


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def configure_logging(level: int = logging.INFO) -> None:
    """Log to stderr with the request id on every line."""
    handler = logging.StreamHandler()
    handler.addFilter(_RequestIdFilter())
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s [%(request_id)s] %(name)s: %(message)s")
    )
    root = logging.getLogger("hisaab")
    root.handlers[:] = [handler]
    root.setLevel(level)


def create_app(container: Container | None = None) -> FastAPI:
    """Build the FastAPI app; with no container, SQLite is opened when the server starts."""
    @asynccontextmanager
    async def lifespan(fastapi_app: FastAPI) -> AsyncIterator[None]:
        if getattr(fastapi_app.state, "container", None) is None:
            # Built only when the server starts, never at import time (DEF-08).
            configure_logging()
            db_path = Path(os.environ.get("HISAAB_DB", "data/hisaab.db"))
            db_path.parent.mkdir(parents=True, exist_ok=True)
            fastapi_app.state.container = build_sqlite(db_path)
        yield
        fastapi_app.state.container.close()

    application = FastAPI(title="Hisaab", version="0.2.0", lifespan=lifespan)
    application.state.container = container

    @application.middleware("http")
    async def request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_var.set(rid)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        return response

    install_error_handlers(application)
    for module in (users, groups, expenses, ledger, reports):
        application.include_router(module.router)
    return application
