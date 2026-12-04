"""审计服务。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.context import get_request_id
from app.core.pagination import Page, PageParams
from app.models.audit import AuditLog
from app.repositories.audit import AuditRepository


class AuditService:
	def __init__(self, session: AsyncSession) -> None:
		self.session = session
		self.repo = AuditRepository(session)

	async def record(
			self,
			*,
			actor_id: int | None,
			action: str,
			entity_type: str,
			entity_id: int | str,
			details: dict[str, Any] | None = None,
	) -> None:
		"""只 add + flush，由调用方与业务变更一起 commit。"""
		await self.repo.add(
			AuditLog(
				actor_id=actor_id,
				action=action,
				entity_type=entity_type,
				entity_id=str(entity_id),
				details=details,
				request_id=get_request_id(),
			)
		)

	async def list_logs(
			self,
			params: PageParams,
			*,
			actor_id: int | None = None,
			action: str | None = None,
			entity_type: str | None = None,
			entity_id: str | None = None,
	) -> Page[AuditLog]:
		# 查询数据库，获取数据
		logs, total = await self.repo.list_logs(
			offset=params.offset,
			limit=params.page_size,
			actor_id=actor_id,
			action=action,
			entity_type=entity_type,
			entity_id=entity_id,
		)
		return Page(items=logs, total=total, page=params.page, page_size=params.page_size)
