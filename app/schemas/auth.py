from typing import Self

from pydantic import Field, field_validator, model_validator

from app.schemas.common import StrictModel
from app.schemas.user import ensure_password_strength


class RefreshRequest(StrictModel):
    refresh_token: str = Field(min_length=10, repr=False)


class TokenPair(StrictModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="access_token 有效期（秒）")


class ChangePasswordRequest(StrictModel):
    current_password: str = Field(min_length=1, max_length=128, repr=False)
    new_password: str = Field(min_length=10, max_length=128, repr=False)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return ensure_password_strength(value)

    @model_validator(mode="after")
    def reject_same_password(self) -> Self:
        if self.current_password == self.new_password:
            raise ValueError("新密码不能与当前密码相同")
        return self
