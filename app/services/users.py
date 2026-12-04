"""用户管理服务（管理员能力）。"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, UnprocessableError
from app.core.pagination import Page, PageParams
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.users import UserRepository
from app.schemas.user import UserAdminUpdate
from app.services.audit import AuditService


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.users = UserRepository(session)
        self.audit = AuditService(session)

    async def list_users(
        self,
        params: PageParams,
        *,
        search: str | None = None,
        role: UserRole | None = None,
        is_active: bool | None = None,
    ) -> Page[User]:
        users, total = await self.users.list_users(
            offset=params.offset,
            limit=params.page_size,
            search=search,
            role=role,
            is_active=is_active,
        )
        return Page(items=users, total=total, page=params.page, page_size=params.page_size)

    async def list_staff(self) -> list[User]:
        return await self.users.list_staff()

    async def get_user(self, user_id: int) -> User:
        user = await self.users.get(user_id)
        if user is None:
            raise NotFoundError("用户不存在", code="user_not_found")
        return user

    async def update_user(self, actor: User, user_id: int, data: UserAdminUpdate) -> User:
        target = await self.get_user(user_id)
        fields = data.model_fields_set

        if "role" in fields and data.role is None:
            raise UnprocessableError("role 不能为 null", code="invalid_role")
        if "is_active" in fields and data.is_active is None:
            raise UnprocessableError("is_active 不能为 null", code="invalid_is_active")

        if target.id == actor.id and (
            ("role" in fields and data.role != target.role)
            or ("is_active" in fields and data.is_active is False)
        ):
            raise ForbiddenError(
                "不能修改自己的角色或停用自己的账号", code="self_management_forbidden"
            )

        removes_active_admin = (
            target.role is UserRole.ADMIN
            and target.is_active
            and (
                ("role" in fields and data.role is not UserRole.ADMIN)
                or ("is_active" in fields and data.is_active is False)
            )
        )
        if removes_active_admin:
            active_admins = await self.users.count_active_admins()
            if active_admins <= 1:
                raise ConflictError(
                    "系统至少需要保留一名启用状态的管理员",
                    code="last_admin_protected",
                )

        changes: dict[str, object] = {}
        if "role" in fields and data.role is not None and data.role != target.role:
            changes["role"] = {"from": target.role.value, "to": data.role.value}
            target.role = data.role
        if (
            "is_active" in fields
            and data.is_active is not None
            and data.is_active != target.is_active
        ):
            changes["is_active"] = {"from": target.is_active, "to": data.is_active}
            target.is_active = data.is_active

        if changes:
            await self.audit.record(
                actor_id=actor.id,
                action="user.updated",
                entity_type="user",
                entity_id=target.id,
                details={"changes": changes},
            )
            await self.session.commit()
        return target
