"""工单领域服务：权限、状态机、乐观锁、审计都在这里收口。"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.exc import StaleDataError

from app.core.exceptions import (
	ConflictError,
	ForbiddenError,
	NotFoundError,
	UnprocessableError,
)
from app.core.pagination import Page, PageParams
from app.models.comment import Comment
from app.models.enums import ALLOWED_TRANSITIONS, TicketPriority, TicketStatus
from app.models.ticket import Ticket
from app.models.user import User
from app.repositories.comments import CommentRepository
from app.repositories.tickets import SortField, SortOrder, TicketRepository
from app.repositories.users import UserRepository
from app.schemas.comment import CommentCreate
from app.schemas.ticket import (
    TicketCreate,
    TicketStats,
    TicketStatsPriority,
    TicketStatsStatus,
    TicketUpdate,
)
from app.services.audit import AuditService


class TicketService:
	def __init__(self, session: AsyncSession) -> None:
		self.session = session
		self.tickets = TicketRepository(session)
		self.comments = CommentRepository(session)
		self.users = UserRepository(session)
		self.audit = AuditService(session)

	# [进阶] @staticmethod 表示这个方法不需要访问 self；
	# 它只做纯规则判断，容易单测，也不会误用数据库会话。
	@staticmethod
	def _can_view(ticket: Ticket, user: User) -> bool:
		return user.role.is_staff or ticket.requester_id == user.id or ticket.assignee_id == user.id

	async def _get_visible(self, ticket_id: int, user: User) -> Ticket:
		ticket = await self.tickets.get_detail(ticket_id)
		# 无权访问时返回 404 而不是 403，避免泄露“该工单是否存在”
		if ticket is None or not self._can_view(ticket, user):
			raise NotFoundError("工单不存在", code="ticket_not_found")
		return ticket

	async def _commit(self) -> None:
		try:
			await self.session.commit()
		except StaleDataError as exc:
			# [进阶] StaleDataError 由 SQLAlchemy 的 version_id_col 触发：
			# UPDATE 时 WHERE version = 旧值 没匹配到行，说明别人先提交了。
			# 此时 Session 已处于失败状态，必须先 rollback 才能继续使用。
			await self.session.rollback()
			raise ConflictError(
				"工单已被其他人修改，请刷新后重试",
				code="stale_ticket_version",
			) from exc

	async def create_ticket(self, user: User, data: TicketCreate) -> Ticket:
		ticket = Ticket(
			title=data.title,
			description=data.description,
			priority=data.priority,
			status=TicketStatus.OPEN,
			requester_id=user.id,
			requester=user,
		)
		await self.tickets.add(ticket)
		await self.audit.record(
			actor_id=user.id,
			action="ticket.created",
			entity_type="ticket",
			entity_id=ticket.id,
			details={"priority": ticket.priority.value, "status": ticket.status.value},
		)
		await self._commit()
		return ticket

	async def list_tickets(
			self,
			user: User,
			params: PageParams,
			*,
			status: TicketStatus | None = None,
			priority: TicketPriority | None = None,
			assignee_id: int | None = None,
			search: str | None = None,
			sort_by: SortField = "created_at",
			sort_order: SortOrder = "desc",
	) -> Page[Ticket]:
		tickets, total = await self.tickets.list_tickets(
			offset=params.offset,
			limit=params.page_size,
			viewer_id=user.id,
			can_view_all=user.role.is_staff,  # 权限分配
			status=status,
			priority=priority,
			assignee_id=assignee_id,
			search=search,
			sort_by=sort_by,
			sort_order=sort_order,
		)
		return Page(items=tickets, total=total, page=params.page, page_size=params.page_size)

	async def get_ticket(self, user: User, ticket_id: int) -> Ticket:
		return await self._get_visible(ticket_id, user)

	async def update_ticket(self, user: User, ticket_id: int, data: TicketUpdate) -> Ticket:
		ticket = await self._get_visible(ticket_id, user)
		# 传入进来的参数
		fields = data.model_fields_set

		# [进阶] 这是业务层的“快速失败”：客户端带旧 version 时直接 409，
		# 不必等到 UPDATE 才让 SQLAlchemy 抛 StaleDataError。
		if data.version is not None and data.version != ticket.version:
			raise ConflictError(
				"工单已被其他人修改，请刷新后重试",
				code="stale_ticket_version",
				details={"current_version": ticket.version},
			)

		is_requester = ticket.requester_id == user.id
		if not user.role.is_staff:
			if "assignee_id" in fields:
				raise ForbiddenError(
					"只有客服或管理员可以分配工单", code="assignee_change_forbidden"
				)
			if "status" in fields:
				if data.status is None:
					raise UnprocessableError("status 不能为 null", code="invalid_status")
				# 提单人只能在 open 状态取消自己的工单
				if not (
						ticket.status is TicketStatus.OPEN and data.status is TicketStatus.CANCELLED
				):
					raise ForbiddenError(
						"提单人只能取消处于 open 状态的工单",
						code="status_change_forbidden",
					)
			content_fields = {"title", "description", "priority"} & fields
			if content_fields and ticket.status is not TicketStatus.OPEN:
				raise UnprocessableError(
					"工单进入处理流程后，提单人不能再修改内容",
					code="ticket_content_locked",
				)
			if not is_requester:
				raise NotFoundError("工单不存在", code="ticket_not_found")

		# 校验状态机
		if "status" in fields and data.status is not None and data.status is not ticket.status:
			allowed = ALLOWED_TRANSITIONS[ticket.status]
			if data.status not in allowed:
				raise UnprocessableError(
					f"不允许从 {ticket.status.value} 变更为 {data.status.value}",
					code="invalid_status_transition",
					details={
						"current_status": ticket.status.value,
						"allowed_transitions": sorted(item.value for item in allowed),
					},
				)

		# 校验被指派人必须是启用状态的客服/管理员
		new_assignee: User | None = None
		if "assignee_id" in fields:
			if data.assignee_id is None:
				new_assignee = None
			else:
				new_assignee = await self.users.get(data.assignee_id)
				if new_assignee is None or not new_assignee.is_active:
					raise UnprocessableError("被指派人不存在或已停用", code="invalid_assignee")
				if not new_assignee.role.is_staff:
					raise UnprocessableError(
						"只能将工单指派给客服或管理员", code="invalid_assignee_role"
					)

		# ===== 应用 PATCH 差异 =====
		# 这里只把“客户端明确传了、值确实不同”的字段写入 ORM 对象；
		# 未传的字段保持原值，避免 PATCH 退化成整体覆盖。
		changes: list[str] = []
		status_before = ticket.status

		# 标题：未传 / 显式 null / 值未变化，都不更新。
		# 只有真正变化才记入 changes，供后面的审计使用。
		if "title" in fields and data.title is not None and data.title != ticket.title:
			ticket.title = data.title
			changes.append("title")

		# 描述：与标题相同，三条件同时满足才赋值。
		if (
				"description" in fields
				and data.description is not None
				and data.description != ticket.description
		):
			ticket.description = data.description
			changes.append("description")

		# 优先级：只有提交了合法且不同的值才更新。
		if "priority" in fields and data.priority is not None and data.priority != ticket.priority:
			ticket.priority = data.priority
			changes.append("priority")

		# 处理人：assignee_id=None 是合法操作，表示“取消指派”，
		# 所以这里不写 is not None，而是直接和当前值比较。
		# assignee_id 维护数据库外键；assignee 维护 ORM 关系，
		# 二者同时赋值，响应序列化时就不需要再异步懒加载。
		if "assignee_id" in fields and data.assignee_id != ticket.assignee_id:
			ticket.assignee_id = data.assignee_id
			ticket.assignee = new_assignee
			changes.append("assignee_id")

		# 状态：只有提交了、且和当前状态不同才流转。
		# 合法性已在上面通过 ALLOWED_TRANSITIONS 校验。
		if "status" in fields and data.status is not None and data.status is not ticket.status:
			ticket.status = data.status

			# closed_at 的语义：
			# - closed：写入实际关闭时间；
			# - cancelled：取消不等于关闭，不修改 closed_at；
			# - 其他状态（重新打开）：清空关闭时间。
			if data.status is TicketStatus.CLOSED:
				ticket.closed_at = datetime.now(UTC)
			elif data.status is not TicketStatus.CANCELLED:
				ticket.closed_at = None

			changes.append("status")

		# 只有实际发生变化才写审计并提交事务；
		# 如果客户端提交的值与当前完全相同，直接返回，不产生无意义日志。
		if changes:
			await self.audit.record(
				actor_id=user.id,
				action="ticket.updated",
				entity_type="ticket",
				entity_id=ticket.id,
				details={
					"changed_fields": changes,
					"status_from": status_before.value,
					"status_to": ticket.status.value,
				},
			)
			await self._commit()
		return ticket

	async def list_comments(
			self,
			user: User,
			ticket_id: int,
			params: PageParams,
	) -> Page[Comment]:
		await self._get_visible(ticket_id, user)
		comments, total = await self.comments.list_for_ticket(
			ticket_id=ticket_id,
			offset=params.offset,
			limit=params.page_size,
			include_internal=user.role.is_staff,
		)
		return Page(items=comments, total=total, page=params.page, page_size=params.page_size)

	async def add_comment(self, user: User, ticket_id: int, data: CommentCreate) -> Comment:
		ticket = await self._get_visible(ticket_id, user)
		if ticket.status is TicketStatus.CLOSED:
			raise UnprocessableError("已关闭的工单不能继续评论", code="ticket_closed")

		# 普通用户即使传入 is_internal=true 也会被降级为公开评论，避免内部信息泄露
		is_internal = data.is_internal and user.role.is_staff
		comment = Comment(
			ticket_id=ticket.id,
			author_id=user.id,
			author=user,
			body=data.body,
			is_internal=is_internal,
		)
		await self.comments.add(comment)
		await self.audit.record(
			actor_id=user.id,
			action="comment.created",
			entity_type="comment",
			entity_id=comment.id,
			details={
				"ticket_id": ticket.id,
				"is_internal": is_internal,
				"requested_internal": data.is_internal,
			},
		)
		await self._commit()
		return comment

	# 工单统计
	async def get_stats(self, user: User) -> TicketStats:
		status_rows, priority_rows, unassigned, assigned_to_me = (
			await self.tickets.get_stats(
				viewer_id=user.id,
				can_view_all=user.role.is_staff,
			)
		)

		status_rows_data = status_rows.mappings().all()
		priority_rows_data = priority_rows.mappings().all()

		# 先转成 {枚举值: 数量}，再交给 Pydantic 补齐缺失的 key。
		status_rows_dict: dict[str, int] = {}
		for info in status_rows_data:
			status_rows_dict[info["status"].value] = info["count"]

		priority_rows_dict: dict[str, int] = {}
		for info in priority_rows_data:
			priority_rows_dict[info["priority"].value] = info["count"]

		by_status = TicketStatsStatus.model_validate(status_rows_dict)
		by_priority = TicketStatsPriority.model_validate(priority_rows_dict)
		return TicketStats(
			by_status=by_status,
			by_priority=by_priority,
			unassigned=unassigned,
			assigned_to_me=assigned_to_me,
		)
