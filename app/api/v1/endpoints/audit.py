from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import AdminUser, AuditServiceDep
from app.core.pagination import Page, PageParams
from app.schemas.audit import AuditRead

router = APIRouter(prefix="/audit-logs", tags=["审计"])


@router.get("", response_model=Page[AuditRead], summary="审计日志（管理员）")
async def list_audit_logs(
    _: AdminUser,
    service: AuditServiceDep,
    params: Annotated[PageParams, Depends()],
    actor_id: Annotated[int | None, Query(ge=1)] = None,
    action: Annotated[str | None, Query(max_length=80)] = None,
    entity_type: Annotated[str | None, Query(max_length=50)] = None,
    entity_id: Annotated[str | None, Query(max_length=64)] = None,
) -> Page[AuditRead]:
    result = await service.list_logs(
        params,
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
    )
    return Page[AuditRead](
        items=[AuditRead.model_validate(log) for log in result.items],
        total=result.total,
        page=result.page,
        page_size=result.page_size,
    )
