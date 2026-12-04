"""请求上下文中间件：生成/透传 X-Request-ID，并写入日志上下文。"""

import re

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.context import new_request_id, reset_request_id, set_request_id

_VALID_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
HEADER = "X-Request-ID"

# 请求上下文管理中间件：利用 ContextVar 设置当前请求链路的上下文 id，
# 用于日志排查和问题记录：请求时设置，响应时清空，并在响应头中返回。
class RequestContextMiddleware(BaseHTTPMiddleware):
    # [进阶] BaseHTTPMiddleware 用 dispatch() 包住后续整个 ASGI 调用链；
    # call_next(request) 会真正执行路由、依赖和 Service。
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get(HEADER, "")
        # 不信任任意客户端输入，避免日志注入或超长 header
        request_id = incoming if _VALID_REQUEST_ID.fullmatch(incoming) else new_request_id()
        request.state.request_id = request_id
        token = set_request_id(request_id)
        try:
            response = await call_next(request)
        finally:
            # [进阶] 必须在 finally 中 reset；即使下游抛异常，
            # 也要恢复上下文，避免污染当前协程的后续请求。
            reset_request_id(token)
        response.headers[HEADER] = request_id
        return response
