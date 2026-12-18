"""Reject oversize bodies before FastAPI's JSON or multipart parsers run."""

import asyncio

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send


class UploadGuard:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        path = scope["path"].rstrip("/")
        if not (
            path.startswith("/api/v1/conversations")
            or path in ("/api/v1/documents", "/api/v1/chat", "/api/v1/retrieval/search")
        ):
            return await self.app(scope, receive, send)

        async def reject(status, detail):
            await JSONResponse({"detail": detail}, status_code=status)(scope, receive, send)

        headers = Headers(scope=scope)
        try:
            declared = int(headers.get("content-length", ""))
        except ValueError:
            return await reject(411, "content_length_required")
        if declared <= 0:
            return await reject(400, "empty_body")
        maximum = (
            scope["state"]["settings"].max_upload_bytes + 65536
            if path == "/api/v1/documents"
            else 16384
        )
        if declared > maximum:
            return await reject(413, "file_too_large")
        expected = "multipart/form-data" if path == "/api/v1/documents" else "application/json"
        if headers.get("content-type", "").split(";")[0].strip().lower() != expected:
            return await reject(415, "unsupported_content_type")
        data = bytearray()
        try:
            async with asyncio.timeout(30):
                while True:
                    message = await receive()
                    if message["type"] == "http.disconnect":
                        return
                    chunk = message.get("body", b"")
                    if len(data) + len(chunk) > maximum:
                        return await reject(413, "file_too_large")
                    data.extend(chunk)
                    if not message.get("more_body"):
                        break
        except TimeoutError:
            return await reject(408, "body_timeout")
        if len(data) != declared:
            return await reject(400, "content_length_mismatch")
        delivered = False

        async def replay() -> Message:
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": bytes(data), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)
