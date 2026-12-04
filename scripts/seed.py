"""创建/检查初始管理员。

用法：
    python -m scripts.seed
    python -m scripts.seed --email admin@corp.com --password 'S3cure-Passw0rd' --name 管理员
"""

import argparse
import asyncio
import sys

from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal, dispose_engine
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.users import UserRepository
from app.schemas.user import UserCreate


def parse_args() -> argparse.Namespace:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="创建 FlowDesk 初始管理员")
    parser.add_argument("--email", default=settings.bootstrap_admin_email)
    parser.add_argument("--password", default=settings.bootstrap_admin_password)
    parser.add_argument("--name", default=settings.bootstrap_admin_name)
    return parser.parse_args()


async def seed(email: str, password: str, name: str) -> int:
    settings = get_settings()
    if settings.is_production and password == settings.bootstrap_admin_password:
        print("拒绝执行：生产环境不能使用默认管理员密码", file=sys.stderr)
        return 2
    try:
        data = UserCreate(email=email, full_name=name, password=password)
    except ValidationError as exc:
        print(f"管理员信息不合法：{exc}", file=sys.stderr)
        return 2

    try:
        async with SessionLocal() as session:
            users = UserRepository(session)
            existing = await users.get_by_email(data.email)
            if existing is not None:
                if existing.role is UserRole.ADMIN:
                    print(f"管理员已存在，无需重复创建：{existing.email} (id={existing.id})")
                    return 0
                print(
                    f"邮箱已存在但不是管理员：{existing.email}；请先人工确认是否提升角色",
                    file=sys.stderr,
                )
                return 1

            admin = User(
                email=data.email,
                full_name=data.full_name,
                hashed_password=hash_password(data.password),
                role=UserRole.ADMIN,
                is_active=True,
            )
            await users.add(admin)
            await session.commit()
            print(f"管理员创建成功：{admin.email} (id={admin.id})")
            return 0
    except OperationalError as exc:
        print(
            f"数据库表不存在或数据库不可用。请先执行：alembic upgrade head\n原始错误：{exc}",
            file=sys.stderr,
        )
        return 1
    finally:
        await dispose_engine()


def main() -> None:
    args = parse_args()
    raise SystemExit(asyncio.run(seed(args.email, args.password, args.name)))


if __name__ == "__main__":
    main()
