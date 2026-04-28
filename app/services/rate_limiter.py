from __future__ import annotations

import math
import time
from dataclasses import dataclass

import redis.asyncio as redis

from app.core.config import Settings, get_settings
from app.models.rate_limit import ApiPriority, LoadState, RateLimitDecision, UserType
from app.services.load import LoadService
from app.services.metrics import MetricsService
from app.services.traffic_predictor import TrafficPredictor


@dataclass(frozen=True)
class BucketPolicy:
    refill_rate: float
    capacity: float
    user_weight: float


USER_POLICIES: dict[UserType, BucketPolicy] = {
    UserType.free: BucketPolicy(refill_rate=1.5, capacity=12.0, user_weight=1.0),
    UserType.premium: BucketPolicy(refill_rate=6.0, capacity=60.0, user_weight=4.0),
    UserType.admin: BucketPolicy(refill_rate=100.0, capacity=1000.0, user_weight=50.0),
}

API_WEIGHTS: dict[ApiPriority, float] = {
    ApiPriority.critical: 5.0,
    ApiPriority.normal: 2.0,
    ApiPriority.low: 0.75,
}

ROUTE_PRIORITY: dict[str, ApiPriority] = {
    "/api/login": ApiPriority.critical,
    "/api/payment": ApiPriority.critical,
    "/api/search": ApiPriority.normal,
    "/api/analytics": ApiPriority.low,
}


class RateLimiterService:
    def __init__(
        self,
        redis_client: redis.Redis,
        load_service: LoadService | None = None,
        predictor: TrafficPredictor | None = None,
        metrics: MetricsService | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.redis = redis_client
        self.settings = settings or get_settings()
        self.load_service = load_service or LoadService(redis_client, self.settings)
        self.predictor = predictor or TrafficPredictor(redis_client)
        self.metrics = metrics or MetricsService(redis_client, self.settings)

    async def evaluate(self, user_id: str, user_type: UserType, route: str) -> RateLimitDecision:
        route = self._normalize_route(route)
        priority = ROUTE_PRIORITY.get(route, ApiPriority.normal)
        now = time.time()
        load = await self.load_service.get_load()
        predicted_pressure = await self.predictor.observe(route, now)
        burst_score = await self._record_and_score_burst(user_id, route, now)
        refill_rate, capacity, reason = self._dynamic_policy(user_type, priority, load, burst_score, predicted_pressure)

        decision = await self._consume_token(
            user_id=user_id,
            user_type=user_type,
            route=route,
            priority=priority,
            load=load,
            burst_score=burst_score,
            predicted_pressure=predicted_pressure,
            refill_rate=refill_rate,
            capacity=capacity,
            reason=reason,
            now=now,
        )
        await self.metrics.record(decision)
        return decision

    def _dynamic_policy(
        self,
        user_type: UserType,
        priority: ApiPriority,
        load: LoadState,
        burst_score: int,
        predicted_pressure: float,
    ) -> tuple[float, float, str]:
        base = USER_POLICIES[user_type]
        priority_weight = API_WEIGHTS[priority]
        weighted_share = math.sqrt(base.user_weight * priority_weight)
        multiplier = weighted_share / 2.0
        reasons: list[str] = ["dynamic allocation"]

        if load.pressure >= self.settings.high_load_threshold:
            overload = min(1.0, (load.pressure - self.settings.high_load_threshold) / 0.30)
            if priority == ApiPriority.low:
                multiplier *= max(0.10, 1.0 - 0.85 * overload)
                reasons.append("low priority throttled")
            elif priority == ApiPriority.normal:
                multiplier *= max(0.35, 1.0 - 0.45 * overload)
                reasons.append("normal priority reduced under load")
            else:
                multiplier *= max(0.85, 1.0 - 0.10 * overload)
                reasons.append("critical priority protected")

        if burst_score > self.settings.burst_threshold and user_type != UserType.admin:
            burst_factor = min(0.65, (burst_score - self.settings.burst_threshold) / self.settings.burst_threshold)
            multiplier *= max(0.25, 1.0 - burst_factor)
            reasons.append("burst detected")

        if predicted_pressure > 0.75 and priority != ApiPriority.critical:
            multiplier *= 0.80
            reasons.append("predicted traffic pressure")

        if priority == ApiPriority.critical:
            multiplier = max(multiplier, 2.0)
        if user_type == UserType.admin:
            multiplier = max(multiplier, 10.0)

        refill_rate = max(0.05, base.refill_rate * multiplier)
        capacity = max(1.0, base.capacity * multiplier)
        return refill_rate, capacity, ", ".join(reasons)

    async def _consume_token(
        self,
        user_id: str,
        user_type: UserType,
        route: str,
        priority: ApiPriority,
        load: LoadState,
        burst_score: int,
        predicted_pressure: float,
        refill_rate: float,
        capacity: float,
        reason: str,
        now: float,
    ) -> RateLimitDecision:
        bucket_key = f"user:{user_id}:bucket"
        raw_bucket = await self.redis.hgetall(bucket_key)
        previous_tokens = float(raw_bucket.get("tokens", capacity))
        previous_ts = float(raw_bucket.get("updated_at", now))
        elapsed = max(0.0, now - previous_ts)
        tokens = min(capacity, previous_tokens + elapsed * refill_rate)

        if priority == ApiPriority.critical and user_type in {UserType.premium, UserType.admin}:
            required_tokens = 0.1
        else:
            required_tokens = 1.0

        allowed = tokens >= required_tokens
        retry_after = 0
        if allowed:
            tokens -= required_tokens
            final_reason = "allowed"
        else:
            missing = required_tokens - tokens
            retry_after = max(1, math.ceil(missing / max(refill_rate, 0.05)))
            final_reason = self._block_reason(reason, priority, load, burst_score)

        await self.redis.hset(
            bucket_key,
            mapping={
                "tokens": tokens,
                "updated_at": now,
                "dynamic_refill_rate": refill_rate,
                "dynamic_capacity": capacity,
                "user_type": user_type,
                "last_route": route,
            },
        )
        await self.redis.expire(bucket_key, 3600)

        return RateLimitDecision(
            allowed=allowed,
            user_id=user_id,
            user_type=user_type,
            route=route,
            api_priority=priority,
            reason=final_reason,
            retry_after=retry_after,
            tokens_remaining=tokens,
            dynamic_refill_rate=refill_rate,
            dynamic_capacity=capacity,
            load=load,
            burst_score=burst_score,
            predicted_pressure=predicted_pressure,
            metadata={"policy_reason": reason},
        )

    async def _record_and_score_burst(self, user_id: str, route: str, now: float) -> int:
        safe_route = route.strip("/").replace("/", ":")
        key = f"user:{user_id}:burst:{safe_route}"
        window_start = now - self.settings.burst_window_seconds
        member = f"{now}:{id(now)}"
        async with self.redis.pipeline(transaction=False) as pipe:
            pipe.zadd(key, {member: now})
            pipe.zremrangebyscore(key, 0, window_start)
            pipe.expire(key, self.settings.burst_window_seconds * 3)
            pipe.zcard(key)
            _, _, _, count = await pipe.execute()
        return int(count)

    @staticmethod
    def _normalize_route(route: str) -> str:
        if not route.startswith("/"):
            return f"/{route}"
        return route

    @staticmethod
    def _block_reason(reason: str, priority: ApiPriority, load: LoadState, burst_score: int) -> str:
        if priority == ApiPriority.low and load.pressure >= 0.70:
            return "low priority throttled"
        if burst_score > 18:
            return "burst detected"
        return reason
