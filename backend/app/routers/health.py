from fastapi import APIRouter
from sqlalchemy import text

from app.infra.database import SessionDep
from app.schemas.common import HealthResponse

router = APIRouter(tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    operation_id="get_health",
    summary="获取健康状态",
    response_description="请求成功",
)
async def get_health(session: SessionDep) -> HealthResponse:
    await session.execute(text("SELECT 1"))
    return HealthResponse(status="ok", database="ok")
