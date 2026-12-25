
import asyncio
from collections import defaultdict, deque
import logging
from threading import Lock
from time import monotonic, perf_counter
from contextlib import asynccontextmanager
from uuid import uuid4

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse
from starlette.requests import Request

from app.config import settings
from app.api.v1.router import api_router
from app.services.reminder_service import run_reminder_scheduler


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
access_logger = logging.getLogger("lifeos.access")

_metrics_lock = Lock()
_metrics = {
    "requests_total": 0,
    "requests_4xx": 0,
    "requests_5xx": 0,
    "rate_limited_total": 0,
    "duration_ms_sum": 0.0,
}

_rate_limit_lock = Lock()
_rate_limit_buckets: dict[tuple[str, str], deque[float]] = defaultdict(deque)


def _check_rate_limit(client_key: str, bucket: str, limit: int, window_seconds: float = 60.0) -> int | None:
    now = monotonic()
    cutoff = now - window_seconds
    with _rate_limit_lock:
        timestamps = _rate_limit_buckets[(client_key, bucket)]
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()
        if len(timestamps) >= limit:
            retry_after = max(1, int(window_seconds - (now - timestamps[0])) + 1)
            return retry_after
        timestamps.append(now)
    return None


def reset_rate_limiter() -> None:
    with _rate_limit_lock:
        _rate_limit_buckets.clear()


@asynccontextmanager
async def lifespan(_: FastAPI):
    reminder_task = asyncio.create_task(run_reminder_scheduler())
    try:
        yield
    finally:
        reminder_task.cancel()
        try:
            await reminder_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="AI-powered Personal Operating System",
    debug=settings.debug_enabled,
    lifespan=lifespan
)


def _apply_security_headers(response, path: str) -> None:
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=(), payment=()",
    )
    if path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    if settings.APP_ENV.casefold() == "production":
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    request_id = uuid4().hex
    request.state.request_id = request_id
    started_at = perf_counter()

    path = request.url.path
    if settings.RATE_LIMIT_ENABLED and path.startswith("/api/") and not path.startswith("/api/v1/health"):
        client_host = request.client.host if request.client else "unknown"
        is_auth_route = path.startswith("/api/v1/auth/login") or path.startswith("/api/v1/auth/register")
        bucket = "auth" if is_auth_route else "api"
        limit = (
            settings.AUTH_RATE_LIMIT_REQUESTS_PER_MINUTE
            if is_auth_route
            else settings.RATE_LIMIT_REQUESTS_PER_MINUTE
        )
        retry_after = _check_rate_limit(client_host, bucket, limit)
        if retry_after is not None:
            with _metrics_lock:
                _metrics["rate_limited_total"] += 1
                _metrics["requests_total"] += 1
                _metrics["requests_4xx"] += 1
            limited_response = JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again shortly."},
                headers={"Retry-After": str(retry_after), "X-Request-ID": request_id},
            )
            _apply_security_headers(limited_response, path)
            return limited_response

    try:
        response = await call_next(request)
    except Exception as exc:
        with _metrics_lock:
            _metrics["requests_total"] += 1
            _metrics["requests_5xx"] += 1
        access_logger.error(
            "request_failed request_id=%s method=%s error_type=%s",
            request_id,
            request.method,
            type(exc).__name__,
        )
        raise

    route = request.scope.get("route")
    route_path = getattr(route, "path", "unmatched")
    duration_ms = (perf_counter() - started_at) * 1000
    with _metrics_lock:
        _metrics["requests_total"] += 1
        _metrics["duration_ms_sum"] += duration_ms
        if 400 <= response.status_code < 500:
            _metrics["requests_4xx"] += 1
        elif response.status_code >= 500:
            _metrics["requests_5xx"] += 1
    access_logger.info(
        "request_complete request_id=%s method=%s route=%s status=%s duration_ms=%.2f",
        request_id,
        request.method,
        route_path,
        response.status_code,
        duration_ms,
    )
    response.headers["X-Request-ID"] = request_id
    _apply_security_headers(response, path)
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


app.include_router(
    api_router,
    prefix="/api/v1"
)


@app.get("/metrics", include_in_schema=False)
def prometheus_metrics():
    if not settings.METRICS_ENABLED:
        return JSONResponse(status_code=404, content={"detail": "Metrics disabled."})
    with _metrics_lock:
        snapshot = dict(_metrics)
    total = snapshot["requests_total"]
    avg_ms = (snapshot["duration_ms_sum"] / total) if total else 0.0
    body = "\n".join([
        "# HELP lifeos_http_requests_total Total HTTP requests processed by the API.",
        "# TYPE lifeos_http_requests_total counter",
        f'lifeos_http_requests_total {snapshot["requests_total"]}',
        "# HELP lifeos_http_requests_4xx_total Total 4xx HTTP responses.",
        "# TYPE lifeos_http_requests_4xx_total counter",
        f'lifeos_http_requests_4xx_total {snapshot["requests_4xx"]}',
        "# HELP lifeos_http_requests_5xx_total Total 5xx HTTP responses.",
        "# TYPE lifeos_http_requests_5xx_total counter",
        f'lifeos_http_requests_5xx_total {snapshot["requests_5xx"]}',
        "# HELP lifeos_rate_limited_requests_total Total requests rejected with HTTP 429.",
        "# TYPE lifeos_rate_limited_requests_total counter",
        f'lifeos_rate_limited_requests_total {snapshot["rate_limited_total"]}',
        "# HELP lifeos_http_request_duration_ms_sum Cumulative HTTP request duration in ms.",
        "# TYPE lifeos_http_request_duration_ms_sum counter",
        f'lifeos_http_request_duration_ms_sum {snapshot["duration_ms_sum"]:.2f}',
        "# HELP lifeos_http_request_duration_ms_avg Mean HTTP request duration in ms.",
        "# TYPE lifeos_http_request_duration_ms_avg gauge",
        f"lifeos_http_request_duration_ms_avg {avg_ms:.2f}",
        "",
    ])
    return PlainTextResponse(body, media_type="text/plain; version=0.0.4; charset=utf-8")


@app.get("/")
def root():
    return {
        "message": "Welcome to LifeOS AI",
        "status": "running",
        "version": settings.APP_VERSION
    }
