"""认证服务：注册、登录、刷新令牌。"""

from dataclasses import dataclass
from datetime import UTC, datetime

from anyio import to_thread
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
	AuthenticationError,
	ConflictError,
	ForbiddenError,
	UnprocessableError,
)
from app.core.security import (
	create_access_token,
	create_refresh_token,
	decode_token,
	hash_password,
	token_response_expires_in,
	verify_dummy_password,
	verify_password,
)
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.users import UserRepository
from app.schemas.auth import ChangePasswordRequest
from app.schemas.user import UserCreate
from app.services.audit import AuditService


@dataclass(frozen=True, slots=True)
class IssuedTokens:
	access_token: str
	refresh_token: str
	expires_in: int


class AuthService:
	def __init__(self, session: AsyncSession) -> None:
		self.session = session
		self.users = UserRepository(session)
		self.audit = AuditService(session)

	def _issue_tokens(self, user: User) -> IssuedTokens:
		return IssuedTokens(
			access_token=create_access_token(user.id, user.role.value),
			refresh_token=create_refresh_token(user.id, user.role.value),
			expires_in=token_response_expires_in(),
		)

	async def register(self, data: UserCreate) -> User:
		if await self.users.get_by_email(data.email):
			raise ConflictError("该邮箱已注册", code="email_already_registered")

		# [进阶] Argon2 是 CPU 密集操作，放到线程池，避免阻塞事件循环。
		# to_thread.run_sync 会在线程中执行同步函数，并 await 它的结果。
		hashed = await to_thread.run_sync(hash_password, data.password)
		user = User(
			email=data.email.lower(),
			full_name=data.full_name,
			hashed_password=hashed,
			role=UserRole.REQUESTER,
		)
		await self.users.add(user)
		# 日志记录
		await self.audit.record(
			actor_id=user.id,
			action="user.registered",
			entity_type="user",
			entity_id=user.id,
			details={"role": user.role.value},
		)
		try:
			await self.session.commit()
		except IntegrityError as exc:
			# 两个并发注册请求都可能通过上面的存在性检查，最终依赖数据库唯一约束兜底
			await self.session.rollback()
			raise ConflictError("该邮箱已注册", code="email_already_registered") from exc
		return user

	async def login(self, email: str, password: str) -> tuple[User, IssuedTokens]:
		user = await self.users.get_by_email(email)
		if user is None:
			# [进阶] 即使邮箱不存在也做一次假哈希校验，让响应时间接近真实失败，
			# 降低攻击者通过耗时枚举“哪些邮箱已注册”的可能。
			await to_thread.run_sync(verify_dummy_password, password)
			raise AuthenticationError("邮箱或密码错误", code="invalid_credentials")

		# 密码校验
		valid = await to_thread.run_sync(verify_password, password, user.hashed_password)
		if not valid:
			raise AuthenticationError("邮箱或密码错误", code="invalid_credentials")

		if not user.is_active:
			raise ForbiddenError("账号已被停用，请联系管理员", code="user_inactive")

		user.last_login_at = datetime.now(UTC)

		# 日志记录
		await self.audit.record(
			actor_id=user.id,
			action="auth.login",
			entity_type="user",
			entity_id=user.id,
		)
		await self.session.commit()
		# 返回用户信息，创建token
		return user, self._issue_tokens(user)

	async def refresh(self, refresh_token: str) -> tuple[User, IssuedTokens]:
		# 解密jwt令牌
		claims = decode_token(refresh_token, expected_type="refresh")
		user = await self.users.get(claims.user_id)
		# 账号被删除/停用后，未过期的 refresh token 也必须立即失效
		if user is None or not user.is_active:
			raise AuthenticationError("账号不可用，请重新登录", code="user_unavailable")
		# 日志添加
		await self.audit.record(
			actor_id=user.id,
			action="auth.token_refreshed",
			entity_type="user",
			entity_id=user.id,
			details={"token_jti": claims.jti},
		)
		await self.session.commit()
		# 生成新的token
		return user, self._issue_tokens(user)

	async def change_password(self, user: User, data: ChangePasswordRequest) -> None:
		valid = await to_thread.run_sync(
			verify_password, data.current_password, user.hashed_password
		)
		if not valid:
			raise UnprocessableError("当前密码不正确", code="invalid_current_password")

		user.hashed_password = await to_thread.run_sync(hash_password, data.new_password)
		# 日志记录
		await self.audit.record(
			actor_id=user.id,
			action="auth.password_changed",
			entity_type="user",
			entity_id=user.id,
		)
		await self.session.commit()
