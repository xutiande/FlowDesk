"""业务异常体系。

API 层只负责把异常翻译成 HTTP；业务层抛出的异常不依赖 FastAPI。
这样服务层可以被 CLI、消息消费者或定时任务复用。
"""

from typing import Any


class AppError(Exception):
    """所有可预期业务异常的基类。"""

    status_code: int = 400
    code: str = "bad_request"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        if status_code is not None:
            self.status_code = status_code
        self.details = details
        self.headers = headers


class AuthenticationError(AppError):
    status_code = 401
    code = "authentication_required"


class ForbiddenError(AppError):
    status_code = 403
    code = "permission_denied"


class NotFoundError(AppError):
    status_code = 404
    code = "resource_not_found"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class UnprocessableError(AppError):
    status_code = 422
    code = "business_rule_violation"


class RateLimitError(AppError):
    status_code = 429
    code = "rate_limited"
