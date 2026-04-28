from collections.abc import AsyncIterator

import redis.asyncio as redis
import fakeredis.aioredis
from fastapi import Request

from app.core.config import Settings, get_settings


async def create_redis_client(settings: Settings | None = None) -> redis.Redis:
    cfg = settings or get_settings()
    if cfg.redis_url == "memory://":
        return fakeredis.aioredis.FakeRedis(encoding="utf-8", decode_responses=True)
    return redis.from_url(cfg.redis_url, encoding="utf-8", decode_responses=True)


async def get_redis(request: Request) -> redis.Redis:
    return request.app.state.redis


async def redis_lifespan() -> AsyncIterator[redis.Redis]:
    client = await create_redis_client()
    try:
        yield client
    finally:
        await client.aclose()
