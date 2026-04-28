import random

import redis.asyncio as redis

from app.core.config import Settings, get_settings
from app.models.rate_limit import LoadState


class LoadService:
    def __init__(self, redis_client: redis.Redis, settings: Settings | None = None) -> None:
        self.redis = redis_client
        self.settings = settings or get_settings()
        self.key = "system:load"

    async def get_load(self) -> LoadState:
        data = await self.redis.hgetall(self.key)
        if not data:
            return LoadState(cpu=self.settings.default_cpu_load, memory=self.settings.default_memory_load)
        return LoadState(
            cpu=float(data.get("cpu", self.settings.default_cpu_load)),
            memory=float(data.get("memory", self.settings.default_memory_load)),
        )

    async def set_load(self, cpu: float, memory: float) -> LoadState:
        await self.redis.hset(self.key, mapping={"cpu": cpu, "memory": memory})
        return LoadState(cpu=cpu, memory=memory)

    async def jitter(self) -> LoadState:
        current = await self.get_load()
        cpu = min(1.0, max(0.0, current.cpu + random.uniform(-0.04, 0.06)))
        memory = min(1.0, max(0.0, current.memory + random.uniform(-0.03, 0.05)))
        return await self.set_load(cpu, memory)
