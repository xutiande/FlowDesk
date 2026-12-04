"""数据库引擎与会话。

事务边界约定：
- 读请求：session 自动关闭；
- 写请求：由 Service 在完成所有领域变更和审计写入后显式 commit；
- 任一步骤抛异常：get_db 统一 rollback。
不要把 commit 放在依赖的 yield 之后，否则响应可能已经开始发送，提交失败无法再返回 409/500。
"""

from collections.abc import AsyncIterator
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

_engine_kwargs: dict[str, Any] = {"echo": settings.db_echo, "pool_pre_ping": True}
if settings.is_sqlite:
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs.update({"pool_size": 10, "max_overflow": 20, "pool_recycle": 1800})

engine = create_async_engine(settings.database_url, **_engine_kwargs)
# [进阶] async_sessionmaker 是“会话工厂”，不是全局单例 Session。
# expire_on_commit=False 让 commit 后的对象仍可读取属性，避免响应序列化时再查库。
SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


if settings.is_sqlite:

    # [进阶] event.listens_for 监听底层 DBAPI 连接建立事件。
    # 这里不写业务逻辑，只做 SQLite 特有的连接初始化（开启外键约束）。
    @event.listens_for(engine.sync_engine, "connect")
    def _enable_sqlite_foreign_keys(dbapi_connection: Any, _: Any) -> None:
        """SQLite 默认不启用外键，本地开发也要保证约束真实生效。"""
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


async def get_db() -> AsyncIterator[AsyncSession]:
    # [进阶] FastAPI 的 yield 依赖：请求开始时创建 Session，请求结束后自动关闭。
    # 这里只负责异常回滚，commit 由 Service 显式控制。
    async with SessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def dispose_engine() -> None:
    await engine.dispose()
