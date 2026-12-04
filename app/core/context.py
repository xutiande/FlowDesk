"""请求级上下文。

使用 contextvars 把 request_id / user_id 透传到日志中，避免在每个函数里手工传参。
contextvars 对 asyncio 是协程隔离的，不会串请求。
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from uuid import uuid4

# [进阶] ContextVar 是“协程级全局变量”：同一个事件循环里，
# 不同请求各自持有自己的值，不会像普通模块变量那样串数据。
_request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
_user_id: ContextVar[int | None] = ContextVar("user_id", default=None)


def new_request_id() -> str:
    return uuid4().hex


def get_request_id() -> str | None:
    return _request_id.get()


def set_request_id(value: str) -> Token[str | None]:
    return _request_id.set(value)


def reset_request_id(token: Token[str | None]) -> None:
    # [进阶] set() 返回的 Token 必须用 reset() 还原；
    # 它保证中间件退出后上下文恢复原值，避免污染同一协程的后续任务。
    _request_id.reset(token)


def set_user_id(value: int | None) -> None:
    _user_id.set(value)


def get_user_id() -> int | None:
    return _user_id.get()
