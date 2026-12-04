from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.comment import Comment
from app.repositories.base import BaseRepository


class CommentRepository(BaseRepository[Comment]):
    model = Comment

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def list_for_ticket(
        self,
        *,
        ticket_id: int,
        offset: int,
        limit: int,
        include_internal: bool,
    ) -> tuple[list[Comment], int]:
        conditions = [Comment.ticket_id == ticket_id]
        if not include_internal:
            conditions.append(Comment.is_internal.is_(False))

        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(Comment).where(*conditions)
                )
            ).scalar_one()
        )
        stmt = (
            select(Comment)
            .where(*conditions)
            .options(selectinload(Comment.author))
            .order_by(Comment.created_at.asc(), Comment.id.asc())
            .offset(offset)
            .limit(limit)
        )
        comments = list((await self.session.execute(stmt)).scalars().all())
        return comments, total
