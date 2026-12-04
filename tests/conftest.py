import os
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

# 必须在导入 app 之前设置，确保 Settings 单例读取测试配置
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "SECRET_KEY": "test-secret-key-that-is-long-enough-for-hs256-0123456789",
        "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
        "LOG_JSON": "false",
        "LOG_LEVEL": "WARNING",
    }
)

from app.core.security import create_access_token, hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.enums import UserRole  # noqa: E402
from app.models.user import User  # noqa: E402

TEST_PASSWORD = "TestPass123!"
TEST_PASSWORD_HASH = hash_password(TEST_PASSWORD)


@pytest.fixture
async def db_engine(tmp_path: Path) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine.sync_engine, "connect")
    def _fk(dbapi_connection: object, _: object) -> None:
        cursor = dbapi_connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
def session_factory(db_engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(db_engine, expire_on_commit=False, autoflush=False)


@pytest.fixture
async def client(
    session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncClient]:
    async def override_get_db() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client
    app.dependency_overrides.clear()


UserFactory = Callable[..., Awaitable[User]]
AuthHeaders = Callable[[User], dict[str, str]]


@pytest.fixture
def user_factory(session_factory: async_sessionmaker[AsyncSession]) -> UserFactory:
    counter = 0

    async def create(
        *,
        role: UserRole = UserRole.REQUESTER,
        email: str | None = None,
        password: str = TEST_PASSWORD,
        is_active: bool = True,
        full_name: str | None = None,
    ) -> User:
        nonlocal counter
        counter += 1
        async with session_factory() as session:
            user = User(
                email=(email or f"user{counter}@example.com").lower(),
                full_name=full_name or f"测试用户{counter}",
                hashed_password=TEST_PASSWORD_HASH
                if password == TEST_PASSWORD
                else hash_password(password),
                role=role,
                is_active=is_active,
            )
            session.add(user)
            await session.commit()
            return user

    return create


@pytest.fixture
def auth_headers() -> AuthHeaders:
    def build(user: User) -> dict[str, str]:
        token = create_access_token(user.id, user.role.value)
        return {"Authorization": f"Bearer {token}"}

    return build


@pytest.fixture
async def admin(user_factory: UserFactory) -> User:
    return await user_factory(role=UserRole.ADMIN, email="admin@example.com", full_name="管理员")


@pytest.fixture
async def agent(user_factory: UserFactory) -> User:
    return await user_factory(role=UserRole.AGENT, email="agent@example.com", full_name="客服")


@pytest.fixture
async def requester(user_factory: UserFactory) -> User:
    return await user_factory(
        role=UserRole.REQUESTER, email="requester@example.com", full_name="提单人"
    )
