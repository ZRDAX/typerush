from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter(tags=["system"])


class HealthResponse(BaseModel):
    status: str
    service: str


@router.get("/health", response_model=HealthResponse, summary="Check API process health")
async def health_check() -> HealthResponse:
    """Report process health; dependency checks will be added with persistence setup."""
    return HealthResponse(status="ok", service="typerush-api")
