"""Request-scoped authentication, fail-closed rate limits, and redacted telemetry."""

import hashlib
import hmac
import logging
import re
import time
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app.core.config import LOCAL_WORKSPACE, Settings

logger = logging.getLogger("uvicorn.error.documind")
# Atomic increment and first-request TTL; fixed windows, not a sliding limit.
LIMIT_SCRIPT = """
local n = redis.call('INCR', KEYS[1])
if n == 1 then redis.call('EXPIRE', KEYS[1], 60) end
return n
"""
PUBLIC = {"/api/v1/health", "/api/v1/ready"}


def authenticate(settings: Settings, authorization: str):
    if not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43,128}", authorization):
        return None
    digest = hashlib.sha256(authorization[7:].encode()).hexdigest()
    owner = None
    for key, stored in settings.workspace_token_hashes.items():
        if hmac.compare_digest(digest, stored.get_secret_value()):
            owner = key
    return owner


async def allowed(settings: Settings, key: str, limit: int) -> bool:
    async with Redis.from_url(
        settings.redis_url.get_secret_value(), socket_connect_timeout=2, socket_timeout=2
    ) as client:
        count = await client.eval(LIMIT_SCRIPT, 1, "documind:ratelimit:" + key)
    return int(count) <= limit


def error(status: int, detail: str, headers=None):
    return JSONResponse({"detail": detail}, status_code=status, headers=headers)


def route_group(path: str) -> str:
    for category in (
        "documents",
        "conversations",
        "retrieval",
        "chat",
        "session",
        "health",
        "ready",
    ):
        if path == f"/api/v1/{category}" or path.startswith(f"/api/v1/{category}/"):
            return category
    return "other"


async def security_guard(request: Request, call_next):
    start = time.perf_counter()
    request_id = uuid4().hex
    path = request.url.path.rstrip("/")
    group = route_group(path)
    status = 500
    try:
        try:
            settings = Settings()
        except (ValidationError, ValueError):
            logger.error("Invalid service configuration")
            status = 503
            return error(
                503,
                "configuration_unavailable",
                {"Cache-Control": "no-store", "X-Request-ID": request_id},
            )
        request.state.settings = settings.model_copy(update={"workspace_id": LOCAL_WORKSPACE})
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and origin not in settings.allowed_origins:
                response = error(403, "origin_not_allowed")
            else:
                response = None
        else:
            response = None
        if response is None and settings.auth_mode == "token" and path not in PUBLIC:
            owner = authenticate(settings, request.headers.get("authorization", ""))
            try:
                if owner is None:
                    # Ignore spoofable forwarding headers; all proxy traffic shares its peer bucket.
                    peer = request.client.host if request.client else "unknown"
                    if await allowed(settings, "unauth:" + peer, 30):
                        response = error(
                            401, "authentication_required", {"WWW-Authenticate": "Bearer"}
                        )
                    else:
                        response = error(429, "rate_limit_exceeded", {"Retry-After": "60"})
                else:
                    request.state.settings = settings.model_copy(update={"workspace_id": owner})
                    expensive = request.method == "POST" and group in (
                        "documents",
                        "chat",
                        "retrieval",
                        "conversations",
                    )
                    limit_ok = await allowed(
                        settings, f"workspace:{owner}", settings.requests_per_minute
                    )
                    if limit_ok and expensive:
                        limit_ok = await allowed(
                            settings, f"expensive:{owner}", settings.expensive_requests_per_minute
                        )
                    if not limit_ok:
                        response = error(429, "rate_limit_exceeded", {"Retry-After": "60"})
            except RedisError:
                response = error(503, "rate_limiter_unavailable")
        if response is None:
            response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response
    finally:
        # Do not log paths, queries, tokens, workspace IDs, names, bodies or exceptions.
        logger.info(
            "request id=%s group=%s method=%s status=%s elapsed_ms=%.2f",
            request_id,
            group,
            request.method,
            status,
            (time.perf_counter() - start) * 1000,
        )
