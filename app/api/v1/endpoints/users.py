from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import AdminUser, StaffUser, UserServiceDep
from app.core.pagination import Page, PageParams
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.user import UserAdminUpdate, UserBrief, UserRead

router = APIRouter(prefix="/users", tags=["用户管理"])


@router.get("", response_model=Page[UserRead], summary="用户列表（管理员）")
async def list_users(
    _: AdminUser,
    service: UserServiceDep,
    params: Annotated[PageParams, Depends()],
    q: Annotated[str | None, Query(max_length=100, description="邮箱/姓名模糊搜索")] = None,
    role: UserRole | None = None,
    is_active: bool | None = None,
) -> Page[UserRead]:
    result = await service.list_users(params, search=q, role=role, is_active=is_active)
    return Page[UserRead](
        items=[UserRead.model_validate(user) for user in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )


@router.get("/staff", response_model=list[UserBrief], summary="可指派员工列表（客服/管理员）")
async def list_staff(_: StaffUser, service: UserServiceDep) -> list[UserBrief]:
    staff = await service.list_staff()
    return [UserBrief.model_validate(user) for user in staff]


@router.get("/{user_id}", response_model=UserRead, summary="用户详情（管理员）")
async def get_user(user_id: int, _: AdminUser, service: UserServiceDep) -> User:
    return await service.get_user(user_id)


@router.patch("/{user_id}", response_model=UserRead, summary="调整角色/启停账号（管理员）")
async def update_user(
    user_id: int,
    data: UserAdminUpdate,
    admin: AdminUser,
    service: UserServiceDep,
) -> User:
    return await service.update_user(admin, user_id, data)
