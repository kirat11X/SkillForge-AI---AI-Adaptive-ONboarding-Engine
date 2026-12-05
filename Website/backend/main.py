"""FastAPI application entrypoint, middleware, and route wiring for SkillForge AI."""

from __future__ import annotations

import logging
import os
import threading
import time
import uuid
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .routes.analyze import router as analyze_router
from .routes.profile import router as profile_router
from .routes.reoptimize import router as reoptimize_router
from .services.pipeline_service import warm_up_pipeline


logger = logging.getLogger("skillforge.api")

RATE_LIMIT_REQUESTS = max(1, int(os.getenv("RATE_LIMIT_REQUESTS", "20")))
RATE_LIMIT_WINDOW_SECONDS = max(1, int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60")))

# Comma-separated origins allowed to call the API, e.g. "https://skillforge.vercel.app".
# Unset keeps the permissive local-dev default. ALLOWED_ORIGIN_REGEX additionally matches
# origins by regex, e.g. r"https://.*\.vercel\.app" for Vercel preview deployments.
ALLOWED_ORIGINS = [o.strip().rstrip("/") for o in os.getenv("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
ALLOWED_ORIGIN_REGEX = os.getenv("ALLOWED_ORIGIN_REGEX") or None


class SlidingWindowRateLimiter:
    """Thread-safe per-IP sliding-window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int) -> None:
        self.max_requests = max(1, int(max_requests))
        self.window_seconds = max(1, int(window_seconds))
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    @staticmethod
    def get_client_ip(request: Request) -> str:
        """Resolve originating client IP from X-Forwarded-For or transport peer."""
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            first_ip = forwarded.split(",")[0].strip()
            if first_ip:
                return first_ip
        return request.client.host if request.client else "unknown"

    def check(self, request: Request) -> Optional[int]:
        """Record request for client IP; return ``retry_after`` seconds if rate-limited, else ``None``."""
        client_ip = self.get_client_ip(request)
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            bucket = self._buckets[client_ip]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.max_requests:
                return max(1, int(self.window_seconds - (now - bucket[0])) + 1)
            bucket.append(now)
        return None


_analyze_rate_limiter = SlidingWindowRateLimiter(RATE_LIMIT_REQUESTS, RATE_LIMIT_WINDOW_SECONDS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if ALLOWED_ORIGINS == ["*"] and os.getenv("ENV", "").strip().lower() == "production":
        logger.warning("ALLOWED_ORIGINS is set to '*' in production; configure explicit origins.")
    try:
        warm_up_pipeline()
    except Exception as exc:
        logger.warning("Pipeline warm-up skipped or failed: %s", exc)
    yield


app = FastAPI(
    title="Skillforge Resume Analyzer API",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=ALLOWED_ORIGIN_REGEX,
    allow_credentials=ALLOWED_ORIGINS != ["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_analyze(request: Request, call_next):
    if request.method == "POST" and request.url.path == "/analyze":
        retry_after = _analyze_rate_limiter.check(request)
        if retry_after is not None:
            return JSONResponse(
                status_code=429,
                content={"detail": "Rate limit exceeded. Please try again later."},
                headers={"Retry-After": str(retry_after)},
            )
    return await call_next(request)


@app.middleware("http")
async def security_headers_and_request_logging(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    duration_ms = (time.perf_counter() - start) * 1000.0

    response.headers["X-Request-ID"] = request_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    logger.info(
        "request_id=%s method=%s path=%s status=%s duration_ms=%.2f",
        request_id,
        request.method,
        request.url.path,
        response.status_code,
        duration_ms,
    )
    return response


app.include_router(analyze_router)
app.include_router(profile_router)
app.include_router(reoptimize_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
