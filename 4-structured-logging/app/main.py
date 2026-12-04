from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
from pathlib import Path
import re
import time
import traceback
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
import structlog

from app.db import database, models
from app.config import CORS_ORIGINS
from app.logging_config import configure_logging, safe_device_id
from app.routes.devices import router
from app.routes.analytics import router as analytics_router
from app.routes.auth import router as auth_router
from app.services.device_service import (
    DeviceAlreadyExistsError,
    DeviceNotFoundError,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    configure_logging()
    models.Base.metadata.create_all(bind=database.engine)
    yield


app = FastAPI(title="NetPulse", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware, allow_origins=CORS_ORIGINS, allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH"], allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)
logger = structlog.get_logger("netpulse")
_request_id_pattern = re.compile(r"[A-Za-z0-9_-]{1,64}", re.ASCII)


def request_path(request: Request) -> str:
    route = request.scope.get("route")
    return route.path if route is not None else request.url.path


@app.middleware("http")
async def trace_request(request: Request, call_next):
    structlog.contextvars.clear_contextvars()
    supplied = request.headers.get("X-Request-ID", "")
    request_id = supplied if _request_id_pattern.fullmatch(supplied) else uuid4().hex
    request.state.request_id = request_id
    structlog.contextvars.bind_contextvars(request_id=request_id)
    started = time.perf_counter()
    try:
        try:
            response = await call_next(request)
        except Exception as exc:
            frames = [
                {"file": Path(frame.filename).name, "line": frame.lineno, "function": frame.name}
                for frame in traceback.extract_tb(exc.__traceback__)
            ]
            logger.error(
                "request_failed",
                error_type=type(exc).__name__,
                stack_trace=frames,
            )
            logger.info(
                "request_completed",
                method=request.method,
                path=request_path(request),
                status_code=500,
                duration_ms=round((time.perf_counter() - started) * 1000, 3),
            )
            raise
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        logger.info(
            "request_completed",
            method=request.method,
            path=request_path(request),
            status_code=response.status_code,
            duration_ms=round((time.perf_counter() - started) * 1000, 3),
        )
        return response
    finally:
        structlog.contextvars.clear_contextvars()


@app.exception_handler(DeviceAlreadyExistsError)
async def device_already_exists_handler(
    request: Request, exc: DeviceAlreadyExistsError
) -> JSONResponse:
    logger.warning(
        "device_error", error_type=type(exc).__name__, device_id=safe_device_id(exc.device_id)
    )
    return JSONResponse(status_code=409, content={"detail": str(exc)})


@app.exception_handler(DeviceNotFoundError)
async def device_not_found_handler(
    request: Request, exc: DeviceNotFoundError
) -> JSONResponse:
    logger.warning(
        "device_error", error_type=type(exc).__name__, device_id=safe_device_id(exc.device_id)
    )
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> PlainTextResponse:
    return PlainTextResponse(
        "Internal Server Error",
        status_code=500,
        headers={
            "X-Request-ID": request.state.request_id,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


app.include_router(router)
app.include_router(analytics_router)
app.include_router(auth_router)
