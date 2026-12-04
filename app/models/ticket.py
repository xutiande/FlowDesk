from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy import (
    Enum as SAEnum,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import TicketPriority, TicketStatus

if TYPE_CHECKING:
    from app.models.comment import Comment
    from app.models.user import User


def _status_enum() -> SAEnum:
    return SAEnum(
        TicketStatus,
        name="ticket_status",
        native_enum=False,
        length=20,
        values_callable=lambda enum: [item.value for item in enum],
        create_constraint=True,
        validate_strings=True,
    )


def _priority_enum() -> SAEnum:
    return SAEnum(
        TicketPriority,
        name="ticket_priority",
        native_enum=False,
        length=20,
        values_callable=lambda enum: [item.value for item in enum],
        create_constraint=True,
        validate_strings=True,
    )


class Ticket(TimestampMixin, Base):
    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_status_priority", "status", "priority"),
        Index("ix_tickets_created_at", "created_at"),
        Index("ix_tickets_requester_id", "requester_id"),
        Index("ix_tickets_assignee_id", "assignee_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[TicketStatus] = mapped_column(
        _status_enum(), default=TicketStatus.OPEN, nullable=False
    )
    priority: Mapped[TicketPriority] = mapped_column(
        _priority_enum(), default=TicketPriority.MEDIUM, nullable=False
    )
    requester_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assignee_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # 乐观锁：两个客服同时修改同一工单时，后提交者会收到 409，而不是静默覆盖
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    # [进阶] version_id_col 会改写 UPDATE：
    # WHERE id = ? AND version = 旧值，并把 version + 1。
    # 影响行数为 0 时 SQLAlchemy 抛 StaleDataError。
    __mapper_args__ = {"version_id_col": version}

    # [进阶] 同一张表有两个外键指向 users，必须用 foreign_keys 明确
    # 哪个关系使用哪个外键，否则 SQLAlchemy 无法判断 requester/assignee。
    requester: Mapped[User] = relationship(
        back_populates="requested_tickets", foreign_keys=[requester_id]
    )
    assignee: Mapped[User | None] = relationship(
        back_populates="assigned_tickets", foreign_keys=[assignee_id]
    )
    comments: Mapped[list[Comment]] = relationship(
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="Comment.created_at",
    )
