import asyncio
import secrets
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from app.api.routes import router
from app.core.cache import close_cache, initialize_cache, rate_limit_allow
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.metrics import observe_request, render_metrics
from app.core.tracing import configure_langsmith
from app.db.bootstrap import initialize_database
from app.workflows.runtime import close_workflow_runtime, initialize_workflow_runtime

settings = get_settings()
configure_langsmith(settings)
configure_logging(settings.log_level)
logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(_: FastAPI):
    await asyncio.to_thread(initialize_database)
    await initialize_workflow_runtime()
    await initialize_cache()
    logger.info("application_started", environment=settings.app_env)
    yield
    await close_workflow_runtime()
    await close_cache()
    logger.info("application_stopped")


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Safe, observable business workflows powered by specialized AI agents.",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.backend_cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def safety_middleware(request: Request, call_next):
    path = request.url.path
    if settings.api_key and path.startswith(settings.api_prefix) and not path.endswith("/health"):
        supplied = request.headers.get("x-api-key", "")
        if not secrets.compare_digest(supplied, settings.api_key):
            response = JSONResponse({"detail": "Invalid or missing API key"}, status_code=401)
            observe_request(request.method, path, response.status_code)
            return response
    client = request.client.host if request.client else "unknown"
    if not await rate_limit_allow(client, settings.rate_limit_per_minute):
        response = JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
        observe_request(request.method, path, response.status_code)
        return response
    response = await call_next(request)
    observe_request(request.method, path, response.status_code)
    return response


@app.get("/metrics", include_in_schema=False)
async def metrics() -> PlainTextResponse:
    return PlainTextResponse(render_metrics(), media_type="text/plain; version=0.0.4")


app.include_router(router, prefix=settings.api_prefix)


@app.get("/", include_in_schema=False)
async def root() -> dict[str, str]:
    return {"name": settings.app_name, "docs": "/docs"}
