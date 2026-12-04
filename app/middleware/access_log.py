"""访问日志与耗时统计。

不记录请求体、Authorization、查询字符串，避免密码/令牌进入日志系统。
"""

import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("app.access")


# 访问日志中间件
class AccessLogMiddleware(BaseHTTPMiddleware):
	async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
		started = time.perf_counter()
		status_code = 500
		try:
			response = await call_next(request)
			status_code = response.status_code
			return response
		finally:
			duration_ms = round((time.perf_counter() - started) * 1000, 2)
			logger.info(
				"request completed",
				extra={
					"method": request.method,
					"path": request.url.path,
					"status_code": status_code,
					"duration_ms": duration_ms,
					"client_ip": request.client.host if request.client else None,
				},
			)
