"""安全响应头。"""

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import get_settings


# 响应头中设置中间件：设置一些安全配置的参数
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        headers = response.headers
        headers["X-Content-Type-Options"] = "nosniff"
        headers["X-Frame-Options"] = "DENY"
        headers["Referrer-Policy"] = "no-referrer"
        headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        headers["Cross-Origin-Resource-Policy"] = "same-origin"
        # API 只返回 JSON，禁止被当作页面执行；Swagger 页面单独放行其自身资源
        if (
            not request.url.path.startswith(("/docs", "/redoc"))
            and request.url.path != "/openapi.json"
        ):
            headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        if get_settings().is_production:
            headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        # 不暴露服务器实现细节
        if "server" in headers:
            del headers["server"]
        return response
