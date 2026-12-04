from typing import Any, Literal

from sqlalchemy import Result, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.enums import TicketPriority, TicketStatus
from app.models.ticket import Ticket
from app.repositories.base import BaseRepository

SortField = Literal["created_at", "updated_at"]
SortOrder = Literal["asc", "desc"]


class TicketRepository(BaseRepository[Ticket]):
	model = Ticket

	def __init__(self, session: AsyncSession) -> None:
		super().__init__(session)

	async def get_detail(self, ticket_id: int) -> Ticket | None:
		"""查询详情并预加载关联用户，避免序列化时触发 N+1 或异步懒加载错误。"""
		stmt = (
			select(Ticket)
			.where(Ticket.id == ticket_id)
			.options(selectinload(Ticket.requester), selectinload(Ticket.assignee))
		)
		return (await self.session.execute(stmt)).scalar_one_or_none()

	async def list_tickets(
			self,
			*,
			offset: int,
			limit: int,
			viewer_id: int,
			can_view_all: bool,
			status: TicketStatus | None = None,
			priority: TicketPriority | None = None,
			assignee_id: int | None = None,
			search: str | None = None,
			sort_by: SortField = "created_at",
			sort_order: SortOrder = "desc",
	) -> tuple[list[Ticket], int]:
		# 动态where分配
		conditions = []
		if not can_view_all:
			conditions.append(
				or_(Ticket.requester_id == viewer_id, Ticket.assignee_id == viewer_id)
			)
		if status is not None:
			conditions.append(Ticket.status == status)
		if priority is not None:
			conditions.append(Ticket.priority == priority)
		if assignee_id is not None:
			conditions.append(Ticket.assignee_id == assignee_id)
		if search:
			pattern = f"%{search.strip()}%"
			conditions.append(or_(Ticket.title.ilike(pattern), Ticket.description.ilike(pattern)))

		total = int(
			(
				await self.session.execute(
					select(func.count()).select_from(Ticket).where(*conditions)
				)
			).scalar_one()
		)

		sort_column = Ticket.created_at if sort_by == "created_at" else Ticket.updated_at
		order_clause = sort_column.asc() if sort_order == "asc" else sort_column.desc()
		stmt = (
			select(Ticket)
			.where(*conditions)
			.options(selectinload(Ticket.requester), selectinload(Ticket.assignee))
			.order_by(order_clause, Ticket.id.desc())
			.offset(offset)
			.limit(limit)
		)
		tickets = list((await self.session.execute(stmt)).scalars().all())
		return tickets, total

	async def get_stats(
		self,
		*,
		viewer_id: int,
		can_view_all: bool,
	) -> tuple[
		Result[tuple[Any, Any]],
		Result[tuple[Any, Any]],
		int,
		int,
	]:
		"""按当前用户可见范围聚合工单统计。"""
		conditions = []
		if not can_view_all:
			conditions.append(
				or_(Ticket.requester_id == viewer_id, Ticket.assignee_id == viewer_id)
			)

		# 一次 GROUP BY 分别统计状态和优先级，避免把全部工单读进 Python。
		status_rows = await self.session.execute(
			select(Ticket.status, func.count()).where(*conditions).group_by(Ticket.status)
		)
		priority_rows = await self.session.execute(
			select(Ticket.priority, func.count()).where(*conditions).group_by(Ticket.priority)
		)

		active_conditions = [
			*conditions,
			Ticket.status.in_([TicketStatus.OPEN, TicketStatus.IN_PROGRESS]),
		]

		# 未指派数量必须在“当前用户可见范围”内统计；
		# 不能固定写 requester_id == viewer_id，否则管理员只能看到自己提交的未指派工单。
		unassigned = await self.session.scalar(
			select(func.count())
			.select_from(Ticket)
			.where(*active_conditions, Ticket.assignee_id.is_(None))
		)
		assigned_to_me = await self.session.scalar(
			select(func.count())
			.select_from(Ticket)
			.where(*active_conditions, Ticket.assignee_id == viewer_id)
		)

		return status_rows, priority_rows, int(unassigned or 0), int(assigned_to_me or 0)
