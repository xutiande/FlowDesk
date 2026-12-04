"""FastAPI 依赖：认证、角色守卫、Service 工厂。"""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any

from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.context import set_user_id
from app.core.exceptions import AuthenticationError, ForbiddenError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.users import UserRepository
from app.services.audit import AuditService
from app.services.auth import AuthService
from app.services.tickets import TicketService
from app.services.users import UserService

settings = get_settings()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/token")

DbSession = Annotated[AsyncSession, Depends(get_db)]


async def get_current_user(
		token: Annotated[str, Depends(oauth2_scheme)],
		session: DbSession,
) -> User:
	# 解密jwt，拿到当前jwt用户的角色定位
	claims = decode_token(token, expected_type="access")
	user = await UserRepository(session).get(claims.user_id)
	if user is None:
		raise AuthenticationError("账号不存在", code="user_not_found")
	if not user.is_active:
		raise AuthenticationError("账号已停用", code="user_inactive")

	set_user_id(user.id)
	return user


# [进阶] Annotated[类型, Depends(...)] 把“依赖声明”变成可复用的类型别名。
# 路由参数写成 user: CurrentUser，FastAPI 就会自动执行 token 校验与用户查询。
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(
		*roles: UserRole,
) -> Callable[[User], Coroutine[Any, Any, User]]:
	"""角色守卫工厂。真正的角色来自数据库，而不是 JWT 中的旧 claim。

	[进阶] 这是一个“高阶函数”：它不直接校验，而是返回一个 guard 函数。
	FastAPI 会把这个 guard 当成依赖，在每次请求时执行。
	"""

	async def guard(user: CurrentUser) -> User:
		if user.role not in roles:
			raise ForbiddenError("当前账号无权执行此操作", code="insufficient_role")
		return user

	return guard


AdminUser = Annotated[User, Depends(require_roles(UserRole.ADMIN))]
StaffUser = Annotated[User, Depends(require_roles(UserRole.ADMIN, UserRole.AGENT))]


def get_auth_service(session: DbSession) -> AuthService:
	return AuthService(session)


def get_user_service(session: DbSession) -> UserService:
	return UserService(session)


def get_ticket_service(session: DbSession) -> TicketService:
	return TicketService(session)


def get_audit_service(session: DbSession) -> AuditService:
	return AuditService(session)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
UserServiceDep = Annotated[UserService, Depends(get_user_service)]
TicketServiceDep = Annotated[TicketService, Depends(get_ticket_service)]
AuditServiceDep = Annotated[AuditService, Depends(get_audit_service)]
