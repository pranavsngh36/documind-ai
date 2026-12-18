from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.conversations import router as conversations_router
from app.api.documents import router as documents_router
from app.api.health import router
from app.api.rag import router as rag_router
from app.core.config import Settings
from app.core.security import security_guard
from app.core.upload_guard import UploadGuard

app = FastAPI(title="DocuMind AI", version="0.9.0")
app.add_middleware(UploadGuard)
app.middleware("http")(security_guard)
app.include_router(router)
app.include_router(documents_router)
app.include_router(rag_router)
app.include_router(conversations_router)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, _exc: RequestValidationError):
    return JSONResponse({"detail": "invalid_request"}, status_code=422)


@app.get("/api/v1/session")
def session(request: Request):
    settings: Settings = request.state.settings
    return {"mode": settings.auth_mode, "workspace_id": str(settings.workspace_id)}
