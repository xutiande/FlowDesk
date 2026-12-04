from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import UserRole
from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
	model = User

	def __init__(self, session: AsyncSession) -> None:
		super().__init__(session)

	async def get_by_email(self, email: str) -> User | None:
		result = await self.session.execute(select(User).where(User.email == email.lower()))
		return result.scalar_one_or_none()

	async def list_users(
			self,
			*,
			offset: int,
			limit: int,
			search: str | None = None,
			role: UserRole | None = None,
			is_active: bool | None = None,
	) -> tuple[list[User], int]:
		# 动态where
		conditions = []
		if search:
			pattern = f"%{search.strip()}%"
			conditions.append(or_(User.email.ilike(pattern), User.full_name.ilike(pattern)))
		if role is not None:
			conditions.append(User.role == role)
		if is_active is not None:
			conditions.append(User.is_active.is_(is_active))

		count_stmt = select(func.count()).select_from(User).where(*conditions)

		# 获取用户总数
		total = int((await self.session.execute(count_stmt)).scalar_one())

		stmt = (
			select(User)
			.where(*conditions)
			.order_by(User.created_at.desc(), User.id.desc())
			.offset(offset)
			.limit(limit)
		)
		#
		users = list((await self.session.execute(stmt)).scalars().all())
		return users, total

	async def list_staff(self) -> list[User]:
		"""可被指派的启用员工，供工单详情页的人员选择器使用。"""
		stmt = (
			select(User)
			.where(
				User.is_active.is_(True),
				User.role.in_([UserRole.ADMIN, UserRole.AGENT]),
			)
			.order_by(User.full_name.asc(), User.id.asc())
		)
		return list((await self.session.execute(stmt)).scalars().all())

	async def count_active_admins(self) -> int:
		stmt = (
			select(func.count())
			.select_from(User)
			.where(User.role == UserRole.ADMIN, User.is_active.is_(True))
		)
		return int((await self.session.execute(stmt)).scalar_one())
