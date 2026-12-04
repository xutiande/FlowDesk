from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, String, true
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.enums import UserRole

if TYPE_CHECKING:
    from app.models.comment import Comment
    from app.models.ticket import Ticket


def _role_enum() -> SAEnum:
    return SAEnum(
        UserRole,
        name="user_role",
        native_enum=False,
        length=20,
        values_callable=lambda enum: [item.value for item in enum],
        create_constraint=True,
        validate_strings=True,
    )


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        _role_enum(), default=UserRole.REQUESTER, index=True, nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true(), nullable=False
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    requested_tickets: Mapped[list[Ticket]] = relationship(
        back_populates="requester",
        foreign_keys="Ticket.requester_id",
    )
    assigned_tickets: Mapped[list[Ticket]] = relationship(
        back_populates="assignee",
        foreign_keys="Ticket.assignee_id",
    )
    comments: Mapped[list[Comment]] = relationship(back_populates="author")
