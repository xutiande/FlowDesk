"""统一分页协议。"""

from typing import Annotated, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, computed_field

# [进阶] TypeVar + Generic 让 Page[T] 在类型检查时保留“元素是什么类型”。
# 运行时 Pydantic 会为 Page[UserRead] 生成对应的 JSON Schema。
T = TypeVar("T")


class PageParams:
    """作为 FastAPI 依赖使用，自动完成 page / page_size 参数校验。"""

    def __init__(
        # [进阶] Annotated[int, Query(...)] 把“类型 + 参数约束”写在一起，
        # FastAPI 会据此生成 OpenAPI 参数，并在进入函数前完成校验。
        self,
        page: Annotated[int, Query(ge=1, description="页码，从 1 开始")] = 1,
        page_size: Annotated[int, Query(ge=1, le=100, description="每页条数，最大 100")] = 20,
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


class Page(BaseModel, Generic[T]):
    """泛型分页响应：Page[TicketRead]、Page[UserRead] 都能复用。"""

    items: list[T]
    total: int
    page: int
    page_size: int

    # [进阶] computed_field 不是数据库字段，也不会出现在入参里；
    # 它只在序列化响应时计算，所以前端能拿到 pages/has_next，但调用方不用传。
    @computed_field  # type: ignore[prop-decorator]
    @property
    def pages(self) -> int:
        if self.total == 0:
            return 0
        return (self.total + self.page_size - 1) // self.page_size

    @computed_field  # type: ignore[prop-decorator]
    @property
    def has_next(self) -> bool:
        return self.page < self.pages
