from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import CurrentUser, TicketServiceDep
from app.core.pagination import Page, PageParams
from app.models.comment import Comment
from app.models.enums import TicketPriority, TicketStatus
from app.models.ticket import Ticket
from app.schemas.comment import CommentCreate, CommentRead
from app.schemas.ticket import TicketCreate, TicketRead, TicketStats, TicketSummary, TicketUpdate

router = APIRouter(prefix="/tickets", tags=["工单"])


@router.post(
	"",
	response_model=TicketRead,
	status_code=status.HTTP_201_CREATED,
	summary="创建工单",
)
async def create_ticket(
		data: TicketCreate,
		user: CurrentUser,
		service: TicketServiceDep,
) -> Ticket:
	return await service.create_ticket(user, data)


@router.get("", response_model=Page[TicketSummary], summary="工单列表（按角色自动收窄可见范围）")
async def list_tickets(
		user: CurrentUser,
		service: TicketServiceDep,
		params: Annotated[PageParams, Depends()],
		# [进阶] Python 参数叫 status_filter，是为了避开 fastapi.status 模块；
		# Query(alias="status") 让对外的 URL 仍然是 ?status=open。
		status_filter: Annotated[TicketStatus | None, Query(alias="status")] = None,
		priority: TicketPriority | None = None,
		assignee_id: Annotated[int | None, Query(ge=1)] = None,
		q: Annotated[str | None, Query(max_length=100, description="标题/描述模糊搜索")] = None,
		sort_by: Literal["created_at", "updated_at"] = "created_at",
		sort_order: Literal["asc", "desc"] = "desc",
) -> Page[TicketSummary]:
	result = await service.list_tickets(
		user,
		params,
		status=status_filter,
		priority=priority,
		assignee_id=assignee_id,
		search=q,
		sort_by=sort_by,
		sort_order=sort_order,
	)
	# [进阶] Service 返回 ORM 实体，API 边界显式转成响应 Schema。
	# 这样数据库字段不会因为“刚好同名”而意外泄露。
	return Page[TicketSummary](
		items=[TicketSummary.model_validate(ticket) for ticket in result.items],
		total=result.total,
		page=result.page,
		page_size=result.page_size,
	)


# 工单统计接口
@router.get("/stats", response_model=TicketStats, summary="工单统计")
async def get_stats(
		user: CurrentUser,
		service: TicketServiceDep,
) -> TicketStats:
	return await service.get_stats(user)


@router.get("/{ticket_id}", response_model=TicketRead, summary="工单详情")
async def get_ticket(ticket_id: int, user: CurrentUser, service: TicketServiceDep) -> Ticket:
	return await service.get_ticket(user, ticket_id)


@router.patch("/{ticket_id}", response_model=TicketRead, summary="更新工单/流转状态/指派")
async def update_ticket(
		ticket_id: int,
		data: TicketUpdate,
		user: CurrentUser,
		service: TicketServiceDep,
) -> Ticket:
	return await service.update_ticket(user, ticket_id, data)


@router.get(
	"/{ticket_id}/comments",
	response_model=Page[CommentRead],
	summary="评论列表（内部备注仅员工可见）",
)
async def list_comments(
		ticket_id: int,
		user: CurrentUser,
		service: TicketServiceDep,
		params: Annotated[PageParams, Depends()],
) -> Page[CommentRead]:
	result = await service.list_comments(user, ticket_id, params)
	return Page[CommentRead](
		items=[CommentRead.model_validate(comment) for comment in result.items],
		total=result.total,
		page=result.page,
		page_size=result.page_size,
	)


@router.post(
	"/{ticket_id}/comments",
	response_model=CommentRead,
	status_code=status.HTTP_201_CREATED,
	summary="添加评论/内部备注",
)
async def add_comment(
		ticket_id: int,
		data: CommentCreate,
		user: CurrentUser,
		service: TicketServiceDep,
) -> Comment:
	return await service.add_comment(user, ticket_id, data)
