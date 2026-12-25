import time
import uuid
from collections import defaultdict

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import (
    analytics,
    auth,
    control_tower,
    copilot,
    documents,
    financial,
    findings,
    fleet,
    notifications,
    operations,
    organizations,
    reports,
    research,
    routing,
    search,
    shipments,
    stage4_intelligence,
    stage5_ecosystem,
    warehouses,
)
from app.core.config import get_settings, validate_production_readiness
from app.core.database import engine
from app.core.logging import correlation_id_ctx, setup_logging
from app.workers.worker import get_worker_queue_stats

setup_logging()
settings = get_settings()

app = FastAPI(
    title=settings.APP_NAME,
    version="1.1.0",
    description="Unified Supply Chain & Logistics Intelligence Platform with Explainable Cross-Document Verification.",
    openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
    docs_url=f"{settings.API_V1_PREFIX}/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_rate_buckets: dict[str, list[float]] = defaultdict(list)
_redis_client = None


def _check_rate_limit(client_ip: str) -> bool:
    """Distributed Redis fixed-window rate limit with in-memory fallback."""
    global _redis_client
    limit = settings.RATE_LIMIT_PER_MINUTE
    if settings.REDIS_URL:
        try:
            if _redis_client is None:
                import redis

                _redis_client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=0.5)
            window = int(time.time() // 60)
            key = f"auditflow:ratelimit:{client_ip}:{window}"
            count = _redis_client.incr(key)
            if count == 1:
                _redis_client.expire(key, 65)
            return count <= limit
        except Exception:
            _redis_client = None

    now = time.time()
    bucket = [t for t in _rate_buckets[client_ip] if now - t < 60.0]
    if len(bucket) >= limit:
        _rate_buckets[client_ip] = bucket
        return False
    bucket.append(now)
    _rate_buckets[client_ip] = bucket
    return True


@app.middleware("http")
async def security_and_correlation_middleware(request: Request, call_next) -> Response:
    corr_id = request.headers.get("X-Correlation-ID", str(uuid.uuid4()))
    token = correlation_id_ctx.set(corr_id)

    if settings.APP_ENV != "test":
        client_ip = request.client.host if request.client else "unknown"
        if not _check_rate_limit(client_ip):
            correlation_id_ctx.reset(token)
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please retry shortly."},
            )

    try:
        response: Response = await call_next(request)
    finally:
        correlation_id_ctx.reset(token)

    response.headers["X-Correlation-ID"] = corr_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.get(f"{settings.API_V1_PREFIX}/health", tags=["Health"])
def health_check():
    from sqlalchemy import text

    db_ok = False
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    readiness = validate_production_readiness(settings)
    worker_stats = get_worker_queue_stats()
    return {
        "status": "ok" if db_ok else "degraded",
        "app": settings.APP_NAME,
        "environment": settings.APP_ENV,
        "database_ok": db_ok,
        "database_dialect": readiness["database_dialect"],
        "ai_provider": settings.AI_PROVIDER,
        "ai_degraded": settings.AI_PROVIDER == "none",
        "redis_configured": bool(settings.REDIS_URL),
        "worker_queue": worker_stats,
        "production_readiness": readiness,
    }


app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(organizations.router, prefix=settings.API_V1_PREFIX)
app.include_router(shipments.router, prefix=settings.API_V1_PREFIX)
app.include_router(operations.router, prefix=settings.API_V1_PREFIX)
app.include_router(control_tower.router, prefix=settings.API_V1_PREFIX)
app.include_router(fleet.router, prefix=settings.API_V1_PREFIX)
app.include_router(routing.router, prefix=settings.API_V1_PREFIX)
app.include_router(warehouses.router, prefix=settings.API_V1_PREFIX)
app.include_router(financial.router, prefix=settings.API_V1_PREFIX)
app.include_router(stage4_intelligence.router, prefix=settings.API_V1_PREFIX)
app.include_router(stage5_ecosystem.router, prefix=settings.API_V1_PREFIX)
app.include_router(documents.router, prefix=settings.API_V1_PREFIX)
app.include_router(findings.router, prefix=settings.API_V1_PREFIX)
app.include_router(notifications.router, prefix=settings.API_V1_PREFIX)
app.include_router(search.router, prefix=settings.API_V1_PREFIX)
app.include_router(reports.router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.router, prefix=settings.API_V1_PREFIX)
app.include_router(research.router, prefix=settings.API_V1_PREFIX)
app.include_router(copilot.router, prefix=settings.API_V1_PREFIX)
