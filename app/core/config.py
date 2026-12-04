"""应用配置：所有环境差异都从环境变量进入，代码本身不区分环境。

企业项目的一条重要规则：配置与代码分离。这里使用 pydantic-settings，
它在启动时完成类型转换与校验，配置错误会“快速失败”，而不是运行到一半才报错。
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

Environment = Literal["local", "test", "staging", "production"]

_DEV_SECRET = "dev-only-secret-change-me-before-production-0123456789"


class Settings(BaseSettings):
	"""从环境变量 / .env 读取的强类型配置。"""

	model_config = SettingsConfigDict(
		env_file=".env",
		env_file_encoding="utf-8",
		case_sensitive=False,
		extra="ignore",
	)

	# --- 应用 ---
	app_name: str = "FlowDesk"
	app_version: str = "1.0.0"
	environment: Environment = "local"
	debug: bool = False
	api_v1_prefix: str = "/api/v1"

	# --- 数据库 ---
	database_url: str = "sqlite+aiosqlite:///./flowdesk.db"
	db_echo: bool = False

	# --- 安全 ---
	secret_key: str = _DEV_SECRET
	jwt_algorithm: str = "HS256"
	access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
	refresh_token_expire_days: int = Field(default=7, ge=1, le=30)

	# 逗号分隔，避免 pydantic-settings 对 list 的 JSON 解析歧义
	cors_origins: str = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:5173"
	trusted_hosts: str = "*"

	# --- 日志 ---
	log_level: str = "INFO"
	log_json: bool = True

	# --- 初始化管理员（仅 seed 脚本使用）---
	bootstrap_admin_email: str = "admin@flowdesk.io"
	bootstrap_admin_password: str = "Admin12345!"
	bootstrap_admin_name: str = "平台管理员"

	@field_validator("jwt_algorithm")
	@classmethod
	def validate_jwt_algorithm(cls, value: str) -> str:
		allowed = {"HS256", "HS384", "HS512"}
		if value not in allowed:
			raise ValueError(f"JWT_ALGORITHM 必须是 {sorted(allowed)} 之一")
		return value

	@field_validator("database_url")
	@classmethod
	def normalize_database_url(cls, value: str) -> str:
		"""允许直接粘贴平台提供的 postgresql:// URL，自动切换异步驱动。"""
		if value.startswith("postgresql://"):
			return value.replace("postgresql://", "postgresql+asyncpg://", 1)
		if value.startswith("postgres://"):
			return value.replace("postgres://", "postgresql+asyncpg://", 1)
		if value.startswith("sqlite:///") and not value.startswith("sqlite+aiosqlite:///"):
			return value.replace("sqlite:///", "sqlite+aiosqlite:///", 1)
		return value

	@property
	def cors_origin_list(self) -> list[str]:
		return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

	@property
	def trusted_host_list(self) -> list[str]:
		return [item.strip() for item in self.trusted_hosts.split(",") if item.strip()]

	@property
	def is_production(self) -> bool:
		return self.environment == "production"

	@property
	def is_sqlite(self) -> bool:
		return self.database_url.startswith("sqlite")

	# [进阶] model_validator(mode="after") 在字段各自校验完之后运行，
	# 适合做“跨字段/跨环境”的规则，例如生产环境禁止默认密钥。
	@model_validator(mode="after")
	def validate_production_safety(self) -> "Settings":
		"""生产环境禁止使用开发默认值，防止“能跑但危险”的配置上线。"""
		if self.is_production:
			if len(self.secret_key) < 32 or self.secret_key.startswith(("dev-only", "change-me")):
				raise ValueError("生产环境必须设置至少 32 位的随机 SECRET_KEY")
			if self.debug:
				raise ValueError("生产环境不允许开启 DEBUG")
			if self.cors_origins.strip() == "*":
				raise ValueError("生产环境不允许 CORS 使用通配符 *")
		return self


# [进阶] lru_cache 把 Settings 变成进程内单例：
# 读取 .env/环境变量只发生一次，避免每次依赖注入都重新解析配置。
@lru_cache
def get_settings() -> Settings:
	"""进程内单例。测试中如需切换配置，调用 get_settings.cache_clear()。"""
	return Settings()
