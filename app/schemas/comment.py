from datetime import datetime

from pydantic import Field

from app.schemas.common import ORMModel, StrictModel
from app.schemas.user import UserBrief


class CommentCreate(StrictModel):
    body: str = Field(min_length=1, max_length=5_000)
    is_internal: bool = Field(
        default=False, description="内部备注仅客服/管理员可见，普通用户会被强制忽略"
    )


class CommentRead(ORMModel):
    id: int
    ticket_id: int
    body: str
    is_internal: bool
    author: UserBrief
    created_at: datetime
    updated_at: datetime
