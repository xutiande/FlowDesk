"""Kubernetes 风格探针：liveness 只证明进程活着，readiness 才检查依赖。"""

import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.core.config import get_settings
from app.core.context import get_request_id
from app.db.session import SessionLocal
from app.schemas.common import HealthStatus

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["健康检查"])


@router.get("/live", response_model=HealthStatus, summary="存活探针")
async def liveness() -> HealthStatus:
    settings = get_settings()
    return HealthStatus(status="ok", version=settings.app_version, environment=settings.environment)


@router.get("/ready", response_model=HealthStatus, summary="就绪探针（含数据库检查）")
async def readiness() -> HealthStatus | JSONResponse:
    settings = get_settings()
    try:
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        logger.exception("readiness check failed: database unavailable")
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "dependency_unavailable",
                    "message": "数据库暂不可用",
                    "details": None,
                    "request_id": get_request_id(),
                }
            },
        )
    return HealthStatus(status="ok", version=settings.app_version, environment=settings.environment)
