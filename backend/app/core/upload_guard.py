from fastapi import Request
from fastapi.responses import JSONResponse

from app.core.config import Settings


async def upload_guard(request: Request, call_next):
    if request.method == "POST" and request.url.path.rstrip("/") == "/api/v1/documents":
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
        if size > Settings().max_upload_bytes + 65536:
            return JSONResponse({"detail": "file_too_large"}, status_code=413)
    return await call_next(request)
