from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.deps import AuthServiceDep, CurrentUser
from app.models.user import User
from app.schemas.auth import ChangePasswordRequest, RefreshRequest, TokenPair
from app.schemas.common import Message
from app.schemas.user import UserCreate, UserRead
from app.services.auth import IssuedTokens

router = APIRouter(prefix="/auth", tags=["认证"])

# 创建token响应模型
def _to_token_pair(tokens: IssuedTokens) -> TokenPair:
    return TokenPair(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_in=tokens.expires_in,
    )


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="注册普通用户",
)
async def register(data: UserCreate, service: AuthServiceDep) -> User:
    return await service.register(data)


@router.post(
    "/token",
    response_model=TokenPair,
    summary="登录并获取令牌（OAuth2 password flow，Swagger 可直接授权）",
)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: AuthServiceDep,
) -> TokenPair:
    _, tokens = await service.login(email=form_data.username, password=form_data.password)
    return _to_token_pair(tokens)


@router.post("/refresh", response_model=TokenPair, summary="用刷新令牌换取新令牌")
async def refresh(data: RefreshRequest, service: AuthServiceDep) -> TokenPair:
    _, tokens = await service.refresh(data.refresh_token)
    return _to_token_pair(tokens)


@router.get("/me", response_model=UserRead, summary="当前登录用户")
async def me(user: CurrentUser) -> User:
    return user


@router.post("/change-password", response_model=Message, summary="修改当前账号密码")
async def change_password(
    data: ChangePasswordRequest,
    user: CurrentUser,
    service: AuthServiceDep,
) -> Message:
    await service.change_password(user, data)
    return Message(message="密码已修改")
