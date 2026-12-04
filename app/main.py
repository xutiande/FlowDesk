"""应用入口：只负责装配，不写业务逻辑。

启动：
    uvicorn app.main:app --reload
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from loguru import logger

from app import __version__
from app.api.errors import register_exception_handlers
from app.api.health import router as health_router
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import dispose_engine
from app.middleware.access_log import AccessLogMiddleware
from app.middleware.request_context import RequestContextMiddleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.schemas.common import ServiceInfo


# [进阶] @asynccontextmanager 把“启动前/关闭后”写成同一个生成器：
# yield 之前是 startup，yield 之后是 shutdown；FastAPI 会在应用生命周期中调用它。
@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
	settings = get_settings()
	logger.info(
		"application starting",
		extra={"environment": settings.environment, "version": __version__},
	)
	yield
	await dispose_engine()  # 结束时释放数据库资源
	logger.info("application stopped")


def create_app() -> FastAPI:
	settings = get_settings()
	configure_logging(settings)

	docs_url = None if settings.is_production else "/docs"
	openapi_url = None if settings.is_production else "/openapi.json"

	app = FastAPI(
		title=settings.app_name,
		version=settings.app_version,
		description=(
			"企业工单服务参考实现：JWT 认证、RBAC、分层架构、乐观锁、审计日志、"
			"统一错误协议与可观测性。"
		),
		docs_url=docs_url,
		redoc_url=None,
		openapi_url=openapi_url,
		lifespan=lifespan,
		openapi_tags=[
			{"name": "认证", "description": "注册、登录、刷新令牌、当前用户"},
			{"name": "工单", "description": "工单生命周期、评论与内部备注"},
			{"name": "用户管理", "description": "管理员调整角色与账号状态"},
			{"name": "审计", "description": "不可变操作审计查询"},
			{"name": "健康检查", "description": "liveness / readiness 探针"},
		],
	)
	# 全局异常处理
	register_exception_handlers(app)

	# [进阶] add_middleware 的注册顺序和请求经过顺序相反：
	# 最后注册的 CORS 在最外层，最先注册的 AccessLog 在最内层。
	# 因此请求顺序是 CORS -> RequestContext -> Security -> AccessLog。
	app.add_middleware(AccessLogMiddleware)
	app.add_middleware(SecurityHeadersMiddleware)
	if settings.trusted_host_list != ["*"]:
		app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_host_list)

	app.add_middleware(RequestContextMiddleware)
	app.add_middleware(
		CORSMiddleware,
		allow_origins=settings.cors_origin_list,
		allow_credentials=False,
		allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
		allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
		expose_headers=["X-Request-ID"],
		max_age=600,
	)

	# 路由注册
	app.include_router(health_router)
	app.include_router(api_router, prefix=settings.api_v1_prefix)

	@app.get("/", response_model=ServiceInfo, tags=["系统"])
	async def service_info(request: Request) -> ServiceInfo:
		return ServiceInfo(
			name=settings.app_name,
			version=settings.app_version,
			environment=settings.environment,
			docs=docs_url,
			health=f"{request.base_url}health/ready",
		)

	return app


app = create_app()
