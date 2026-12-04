"""统一异常到 HTTP 的映射。

生产 API 的错误响应必须稳定、可机读、可追踪，同时绝不把堆栈 / SQL / 密码回显给客户端。
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm.exc import StaleDataError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.context import get_request_id
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

_HTTP_CODES = {
    400: "bad_request",
    401: "authentication_required",
    403: "permission_denied",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    415: "unsupported_media_type",
    422: "validation_error",
    429: "rate_limited",
}


def _payload(
    *,
    code: str,
    message: str,
    details: Any | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": get_request_id(),
        }
    }


def _validation_details(exc: RequestValidationError) -> list[dict[str, Any]]:
    """只保留定位信息，移除 input/ctx，防止密码等敏感输入被回显到响应和日志。"""
    details = []
    for error in exc.errors():
        details.append(
            {
                "loc": list(error.get("loc", [])),
                "msg": error.get("msg", "invalid value"),
                "type": error.get("type", "value_error"),
            }
        )
    return details


def register_exception_handlers(app: FastAPI) -> None:
    """把所有异常处理器集中注册到 app 上。

    [进阶] @app.exception_handler(异常类型) 是“注册回调”，不是普通函数调用；
    FastAPI/Starlette 在请求抛异常时按类型找到对应 handler。
    越具体的异常要越先注册/定义，最后的 Exception 才是兜底。
    """

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError) -> JSONResponse:
        if exc.status_code >= 500:
            logger.error("application error: %s", exc.message, exc_info=exc)
        headers = exc.headers
        if exc.status_code == 401 and (headers is None or "WWW-Authenticate" not in headers):
            headers = {**(headers or {}), "WWW-Authenticate": "Bearer"}
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(code=exc.code, message=exc.message, details=exc.details),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_payload(
                code="validation_error",
                message="请求参数校验失败",
                details=_validation_details(exc),
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "请求失败"
        headers = exc.headers
        if exc.status_code == 401 and (headers is None or "WWW-Authenticate" not in headers):
            headers = {**(headers or {}), "WWW-Authenticate": "Bearer"}
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(
                code=_HTTP_CODES.get(exc.status_code, "http_error"),
                message=message,
                details=None,
            ),
            headers=headers,
        )

    @app.exception_handler(StaleDataError)
    async def handle_stale_data(_: Request, exc: StaleDataError) -> JSONResponse:
        logger.warning("optimistic lock conflict: %s", exc)
        return JSONResponse(
            status_code=409,
            content=_payload(
                code="stale_resource",
                message="数据已被其他请求修改，请刷新后重试",
            ),
        )

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(_: Request, exc: IntegrityError) -> JSONResponse:
        # 数据库细节只进服务端日志，客户端只得到稳定的业务错误
        logger.warning("database integrity error: %s", exc)
        return JSONResponse(
            status_code=409,
            content=_payload(code="data_conflict", message="数据冲突，操作未完成"),
        )

    # [进阶] Exception 兜底只负责“记录真实堆栈 + 返回通用错误”。
    # 不要把 exc 的字符串、SQL 或堆栈返回给客户端。
    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled exception")
        return JSONResponse(
            status_code=500,
            content=_payload(
                code="internal_error",
                message="服务内部错误，请稍后重试",
            ),
        )
