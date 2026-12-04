"""集中导出模型，确保 Alembic 与 Base.metadata 能看到全部表。"""

from app.models.audit import AuditLog
from app.models.comment import Comment
from app.models.enums import (
    ALLOWED_TRANSITIONS,
    TicketPriority,
    TicketStatus,
    UserRole,
)
from app.models.ticket import Ticket
from app.models.user import User

__all__ = [
    "ALLOWED_TRANSITIONS",
    "AuditLog",
    "Comment",
    "Ticket",
    "TicketPriority",
    "TicketStatus",
    "User",
    "UserRole",
]
