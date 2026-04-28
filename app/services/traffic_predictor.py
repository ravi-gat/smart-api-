from __future__ import annotations

import time

import redis.asyncio as redis


class TrafficPredictor:
    """Small heuristic predictor based on recent request velocity."""

    def __init__(self, redis_client: redis.Redis, window_seconds: int = 30) -> None:
        self.redis = redis_client
        self.window_seconds = window_seconds

    async def observe(self, route: str, now: float | None = None) -> float:
        timestamp = now or time.time()
        key = f"traffic:{route}:recent"
        async with self.redis.pipeline(transaction=False) as pipe:
            pipe.zadd(key, {str(timestamp): timestamp})
            pipe.zremrangebyscore(key, 0, timestamp - self.window_seconds)
            pipe.expire(key, self.window_seconds * 2)
            pipe.zcard(key)
            _, _, _, count = await pipe.execute()
        return min(1.0, float(count) / max(1.0, self.window_seconds * 8.0))

    async def pressure(self, route: str, now: float | None = None) -> float:
        timestamp = now or time.time()
        key = f"traffic:{route}:recent"
        count = await self.redis.zcount(key, timestamp - self.window_seconds, timestamp)
        return min(1.0, float(count) / max(1.0, self.window_seconds * 8.0))
