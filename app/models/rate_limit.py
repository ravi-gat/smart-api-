from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class UserType(str, Enum):
    free = "free"
    premium = "premium"
    admin = "admin"


class ApiPriority(str, Enum):
    critical = "critical"
    normal = "normal"
    low = "low"


class RouteProfile(BaseModel):
    name: str
    priority: ApiPriority


class LoadState(BaseModel):
    cpu: float = Field(ge=0.0, le=1.0)
    memory: float = Field(ge=0.0, le=1.0)

    @property
    def pressure(self) -> float:
        return max(self.cpu, self.memory)


class RateLimitDecision(BaseModel):
    allowed: bool
    user_id: str
    user_type: UserType
    route: str
    api_priority: ApiPriority
    reason: str
    retry_after: int = 0
    tokens_remaining: float = 0.0
    dynamic_refill_rate: float = 0.0
    dynamic_capacity: float = 0.0
    load: LoadState
    burst_score: int = 0
    predicted_pressure: float = 0.0
    metadata: dict[str, Any] = Field(default_factory=dict)


class GatewayResponse(BaseModel):
    ok: bool = True
    route: str
    user_id: str
    user_type: UserType
    priority: ApiPriority
    allocation: dict[str, Any]


class ErrorResponse(BaseModel):
    error: str = "Rate limit exceeded"
    reason: str
