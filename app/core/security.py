"""密码哈希与 JWT。

注意：
1. 令牌里的 role 只用于展示/追踪，真正的权限判断始终读数据库中的最新角色，
   否则管理员降权后旧令牌仍然拥有高权限。
2. 刷新令牌当前是无状态 JWT。生产环境如果要求“立即注销/单设备下线”，
   需要引入 Redis 白名单或持久化 refresh session（见 README 扩展练习）。
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import uuid4

import jwt
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.core.exceptions import AuthenticationError

TokenType = Literal["access", "refresh"]

_password_hash = PasswordHash.recommended()
# 未知邮箱也执行一次哈希校验，避免通过响应时间枚举已注册邮箱
_DUMMY_HASH = _password_hash.hash("not-a-real-password")


@dataclass(frozen=True, slots=True)
class TokenClaims:
    user_id: int
    role: str
    token_type: TokenType
    jti: str


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, hashed_password: str) -> bool:
    return _password_hash.verify(password, hashed_password)


def verify_dummy_password(password: str) -> None:
    """消耗与真实校验接近的 CPU 时间，降低时序侧信道。"""
    _password_hash.verify(password, _DUMMY_HASH)


def _create_token(
    user_id: int,
    role: str,
    token_type: TokenType,
    expires_delta: timedelta,
) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "role": role,
        "type": token_type,
        "jti": uuid4().hex,
        "iat": now,
        "exp": now + expires_delta,
        "iss": settings.app_name,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: int, role: str) -> str:
    settings = get_settings()
    return _create_token(
        user_id,
        role,
        "access",
        timedelta(minutes=settings.access_token_expire_minutes),
    )


def create_refresh_token(user_id: int, role: str) -> str:
    settings = get_settings()
    return _create_token(
        user_id,
        role,
        "refresh",
        timedelta(days=settings.refresh_token_expire_days),
    )


def decode_token(token: str, expected_type: TokenType) -> TokenClaims:
    settings = get_settings()
    try:
        # [进阶] options={"require": [...]} 强制校验必需声明；
        # issuer 参数会校验 iss，避免拿其他系统签发的 JWT 混进来。
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
            issuer=settings.app_name,
            options={"require": ["exp", "iat", "sub", "type", "jti"]},
        )
    except ExpiredSignatureError as exc:
        raise AuthenticationError(
            "登录凭证已过期，请重新登录",
            code="token_expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InvalidTokenError as exc:
        raise AuthenticationError(
            "无效的登录凭证",
            code="invalid_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    token_type = payload.get("type")
    if token_type != expected_type:
        raise AuthenticationError(
            "令牌类型不正确",
            code="invalid_token_type",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise AuthenticationError(
            "无效的登录凭证",
            code="invalid_token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    return TokenClaims(
        user_id=user_id,
        role=str(payload.get("role", "")),
        token_type=expected_type,
        jti=str(payload["jti"]),
    )


def token_response_expires_in() -> int:
    return get_settings().access_token_expire_minutes * 60
