from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import Settings


async def upload_guard(request: Request, call_next):
    path = request.url.path.rstrip("/")
    if request.method == "POST" and (
        path.startswith("/api/v1/conversations")
        or path
        in (
            "/api/v1/documents",
            "/api/v1/chat",
            "/api/v1/retrieval/search",
        )
    ):
        origin = request.headers.get("origin")
        if origin and origin not in (
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ):
            return JSONResponse({"detail": "origin_not_allowed"}, status_code=403)
        try:
            size = int(request.headers.get("content-length", ""))
        except ValueError:
            return JSONResponse({"detail": "content_length_required"}, status_code=411)
        if size <= 0:
            return JSONResponse({"detail": "empty_body"}, status_code=400)
        max_bytes = Settings().max_upload_bytes + 65536 if path.endswith("/documents") else 16384
        if size > max_bytes:
            return JSONResponse({"detail": "file_too_large"}, status_code=413)
    return await call_next(request)
