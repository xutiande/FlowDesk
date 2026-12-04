from datetime import datetime
from typing import Self

from pydantic import EmailStr, Field, field_validator, model_validator

from app.models.enums import UserRole
from app.schemas.common import ORMModel, StrictModel


def ensure_password_strength(value: str) -> str:
    """注册、改密共用同一套密码策略，避免规则漂移。"""
    if not any(char.islower() for char in value):
        raise ValueError("密码必须包含小写字母")
    if not any(char.isupper() for char in value):
        raise ValueError("密码必须包含大写字母")
    if not any(char.isdigit() for char in value):
        raise ValueError("密码必须包含数字")
    if any(char.isspace() for char in value):
        raise ValueError("密码不能包含空白字符")
    return value


class UserCreate(StrictModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=100)
    password: str = Field(min_length=10, max_length=128, repr=False)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        return ensure_password_strength(value)


class UserRead(ORMModel):
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    is_active: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class UserBrief(ORMModel):
    id: int
    full_name: str
    email: EmailStr


class UserAdminUpdate(StrictModel):
    role: UserRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("至少需要提供一个可修改字段")
        return self
