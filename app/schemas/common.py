from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Message(BaseModel):
    message: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: Any | None = None
    request_id: str | None = None


class ErrorResponse(BaseModel):
    error: ErrorDetail


class StrictModel(BaseModel):
    """输入模型的统一基线：拒绝未声明字段，尽早暴露前后端契约不一致。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class HealthStatus(BaseModel):
    status: str = Field(examples=["ok"])
    version: str
    environment: str


class ServiceInfo(BaseModel):
    name: str
    version: str
    environment: str
    docs: str | None
    health: str
