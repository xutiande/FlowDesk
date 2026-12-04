from datetime import datetime
from typing import Any

from app.schemas.common import ORMModel


class AuditRead(ORMModel):
    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, Any] | None
    request_id: str | None
    created_at: datetime
