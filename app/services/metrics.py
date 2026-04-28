from __future__ import annotations

import json
import time
from typing import Any

import redis.asyncio as redis

from app.core.config import Settings, get_settings
from app.models.rate_limit import RateLimitDecision


class MetricsService:
    def __init__(self, redis_client: redis.Redis, settings: Settings | None = None) -> None:
        self.redis = redis_client
        self.settings = settings or get_settings()

    async def record(self, decision: RateLimitDecision) -> None:
        status = "allowed" if decision.allowed else "blocked"
        route_key = decision.route.strip("/").replace("/", ":")
        user_requests_key = f"user:{decision.user_id}:requests"
        counters_key = "metrics:counters"
        recent_key = "metrics:recent_decisions"
        now = int(time.time())

        event = {
            "ts": now,
            "status": status,
            "user_id": decision.user_id,
            "user_type": decision.user_type,
            "route": decision.route,
            "priority": decision.api_priority,
            "reason": decision.reason,
            "tokens_remaining": round(decision.tokens_remaining, 2),
            "dynamic_refill_rate": round(decision.dynamic_refill_rate, 2),
            "dynamic_capacity": round(decision.dynamic_capacity, 2),
            "load": decision.load.model_dump(),
            "burst_score": decision.burst_score,
        }

        async with self.redis.pipeline(transaction=False) as pipe:
            pipe.hincrby(counters_key, "total", 1)
            pipe.hincrby(counters_key, status, 1)
            pipe.hincrby(counters_key, f"route:{route_key}:{status}", 1)
            pipe.hincrby(counters_key, f"user_type:{decision.user_type}:{status}", 1)
            pipe.zadd(user_requests_key, {str(now): now})
            pipe.zremrangebyscore(user_requests_key, 0, now - self.settings.metrics_ttl_seconds)
            pipe.expire(user_requests_key, self.settings.metrics_ttl_seconds)
            pipe.lpush(recent_key, json.dumps(event, default=str))
            pipe.ltrim(recent_key, 0, 99)
            await pipe.execute()

    async def snapshot(self) -> dict[str, Any]:
        counters = await self.redis.hgetall("metrics:counters")
        recent_raw = await self.redis.lrange("metrics:recent_decisions", 0, 30)
        recent = [json.loads(item) for item in recent_raw]
        users = await self._active_users()
        return {"counters": counters, "recent": recent, "active_users": users}

    async def _active_users(self) -> list[dict[str, Any]]:
        keys = await self.redis.keys("user:*:bucket")
        users: list[dict[str, Any]] = []
        for key in keys[:100]:
            user_id = key.split(":")[1]
            bucket = await self.redis.hgetall(key)
            users.append({"user_id": user_id, "bucket": bucket})
        return users
