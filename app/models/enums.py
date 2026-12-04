"""领域枚举与状态机规则。"""

from enum import StrEnum


class UserRole(StrEnum):
	ADMIN = "admin"
	AGENT = "agent"
	REQUESTER = "requester"

	@property
	def is_staff(self) -> bool:
		# 权限判断
		return self in {UserRole.ADMIN, UserRole.AGENT}


class TicketStatus(StrEnum):
	OPEN = "open"
	IN_PROGRESS = "in_progress"
	RESOLVED = "resolved"
	CLOSED = "closed"
	CANCELLED = "cancelled"


class TicketPriority(StrEnum):
	LOW = "low"
	MEDIUM = "medium"
	HIGH = "high"
	URGENT = "urgent"


# 工单状态不允许随意跳转。把规则放在领域层，而不是散落在各个 endpoint。
ALLOWED_TRANSITIONS: dict[TicketStatus, frozenset[TicketStatus]] = {
	TicketStatus.OPEN: frozenset({TicketStatus.IN_PROGRESS, TicketStatus.CANCELLED}),
	TicketStatus.IN_PROGRESS: frozenset(
		{TicketStatus.OPEN, TicketStatus.RESOLVED, TicketStatus.CANCELLED}
	),
	TicketStatus.RESOLVED: frozenset({TicketStatus.IN_PROGRESS, TicketStatus.CLOSED}),
	TicketStatus.CLOSED: frozenset(),
	TicketStatus.CANCELLED: frozenset({TicketStatus.OPEN}),
}
