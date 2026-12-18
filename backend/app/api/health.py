from typing import Literal

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel

from app.core.config import Settings
from app.services import health


def get_settings(request: Request) -> Settings:
    return request.state.settings


router = APIRouter(prefix="/api/v1", tags=["system"])


class Health(BaseModel):
    status: Literal["ok"]
    version: str


class Readiness(BaseModel):
    status: Literal["ready", "not_ready"]
    postgres_vector: bool
    redis: bool


@router.get("/health", response_model=Health)
def liveness() -> Health:
    return Health(status="ok", version="0.9.0")


@router.get("/ready", response_model=Readiness, responses={503: {"model": Readiness}})
def readiness(response: Response, settings: Settings = Depends(get_settings)) -> Readiness:
    database = health.check_postgres(settings)
    cache = health.check_redis(settings)
    ready = database and cache
    if not ready:
        response.status_code = 503
    return Readiness(
        status="ready" if ready else "not_ready", postgres_vector=database, redis=cache
    )
