from datetime import datetime
from typing import Annotated, Self

from pydantic import BaseModel, Field, computed_field, model_validator

from app.models.enums import TicketPriority, TicketStatus
from app.schemas.common import ORMModel, StrictModel
from app.schemas.user import UserBrief


class TicketCreate(StrictModel):
	title: str = Field(min_length=5, max_length=200)
	description: str = Field(min_length=10, max_length=10_000)
	priority: TicketPriority = TicketPriority.MEDIUM


class TicketUpdate(StrictModel):
	title: str | None = Field(default=None, min_length=5, max_length=200)
	description: str | None = Field(default=None, min_length=10, max_length=10_000)
	priority: TicketPriority | None = None
	status: TicketStatus | None = None
	assignee_id: int | None = Field(default=None, ge=1)
	version: int | None = Field(default=None, ge=1, description="客户端读取到的版本号，用于乐观锁")

	@model_validator(mode="after")
	def validate_update_fields(self) -> Self:
		for field_name in ("title", "description", "priority", "status"):
			if field_name in self.model_fields_set and getattr(self, field_name) is None:
				raise ValueError(f"{field_name} 不能为 null")
		if not (self.model_fields_set - {"version"}):
			raise ValueError("至少需要提供一个待修改字段")
		return self


class TicketSummary(ORMModel):
	id: int
	title: str
	status: TicketStatus
	priority: TicketPriority
	requester: UserBrief
	assignee: UserBrief | None
	version: int
	created_at: datetime
	updated_at: datetime
	closed_at: datetime | None


class TicketRead(TicketSummary):
	description: str


NonNegativeInt = Annotated[int, Field(ge=0)]


class TicketStatsStatus(BaseModel):
	open_data: int = Field(0, alias="open", ge=0)
	in_progress: NonNegativeInt = 0
	resolved: NonNegativeInt = 0
	closed: NonNegativeInt = 0
	cancelled: NonNegativeInt = 0


class TicketStatsPriority(BaseModel):
	low: NonNegativeInt = 0
	medium: NonNegativeInt = 0
	high: NonNegativeInt = 0
	urgent: NonNegativeInt = 0


class TicketStats(ORMModel):
	by_status: TicketStatsStatus
	by_priority: TicketStatsPriority
	unassigned: NonNegativeInt = 0
	assigned_to_me: NonNegativeInt = 0

	@computed_field  # type: ignore[prop-decorator]
	@property
	def total(self) -> int:
		return sum(self.by_status.model_dump().values())
