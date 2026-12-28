
from fastapi import APIRouter, Response, status
from fastapi.responses import RedirectResponse

from app.database.mongodb import mongodb

router = APIRouter()


@router.get("/")
async def root() -> RedirectResponse:
    return RedirectResponse(url="/app/", status_code=302)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/database")
async def database_health(response: Response) -> dict[str, str]:
    if await mongodb.ping():
        return {"status": "ok", "database": "connected"}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "error", "database": "unavailable"}
