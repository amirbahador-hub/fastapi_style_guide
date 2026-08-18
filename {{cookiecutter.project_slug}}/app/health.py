from fastapi import APIRouter, Depends
from starlette.status import HTTP_503_SERVICE_UNAVAILABLE

from app.core.database import Database, get_db
from app.exceptions import AppException

router = APIRouter(prefix="/health")


@router.get("/")
async def check_health() -> str:
    """Liveness. Answers as long as the process is up."""
    return "OK"


@router.get("/ready")
async def check_readiness(database: Database = Depends(get_db)) -> str:
    """Readiness. Answers only once the dependencies are reachable."""
    try:
        await database.ping()
    except Exception as exc:  # any failure here means "not ready"
        raise AppException(
            msg="database is not reachable",
            status_code=HTTP_503_SERVICE_UNAVAILABLE,
        ) from exc
    return "OK"
