from fastapi import FastAPI

from app.api.conversations import router as conversations_router
from app.api.documents import router as documents_router
from app.api.health import router
from app.api.rag import router as rag_router
from app.core.upload_guard import upload_guard

app = FastAPI(title="DocuMind AI", version="0.5.0")
app.middleware("http")(upload_guard)
app.include_router(router)
app.include_router(documents_router)
app.include_router(rag_router)
app.include_router(conversations_router)
