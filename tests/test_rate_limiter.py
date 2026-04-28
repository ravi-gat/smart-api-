import pytest

from app.core.config import Settings
from app.models.rate_limit import ApiPriority, LoadState, UserType
from app.services.load import LoadService
from app.services.rate_limiter import RateLimiterService


@pytest.fixture
def settings() -> Settings:
    return Settings(
        REDIS_URL="redis://localhost:6379/0",
        burst_threshold=5,
        burst_window_seconds=10,
        high_load_threshold=0.70,
    )


async def test_premium_gets_more_capacity_than_free(redis_client, settings):
    limiter = RateLimiterService(redis_client, settings=settings)

    free_refill, free_capacity, _ = limiter._dynamic_policy(
        UserType.free, ApiPriority.normal, LoadState(cpu=0.2, memory=0.2), 0, 0.0
    )
    premium_refill, premium_capacity, _ = limiter._dynamic_policy(
        UserType.premium, ApiPriority.normal, LoadState(cpu=0.2, memory=0.2), 0, 0.0
    )

    assert premium_refill > free_refill
    assert premium_capacity > free_capacity


async def test_low_priority_is_reduced_under_high_load(redis_client, settings):
    limiter = RateLimiterService(redis_client, settings=settings)
    normal_refill, normal_capacity, _ = limiter._dynamic_policy(
        UserType.free, ApiPriority.normal, LoadState(cpu=0.9, memory=0.8), 0, 0.0
    )
    low_refill, low_capacity, reason = limiter._dynamic_policy(
        UserType.free, ApiPriority.low, LoadState(cpu=0.9, memory=0.8), 0, 0.0
    )

    assert low_refill < normal_refill
    assert low_capacity < normal_capacity
    assert "low priority throttled" in reason


async def test_token_bucket_blocks_after_capacity(redis_client, settings):
    load_service = LoadService(redis_client, settings)
    await load_service.set_load(cpu=0.2, memory=0.2)
    limiter = RateLimiterService(redis_client, load_service=load_service, settings=settings)

    decisions = [
        await limiter.evaluate("free-1", UserType.free, "/api/analytics")
        for _ in range(20)
    ]

    assert any(decision.allowed for decision in decisions)
    assert any(not decision.allowed for decision in decisions)
    assert decisions[-1].retry_after >= 1


async def test_critical_premium_login_is_protected(redis_client, settings):
    load_service = LoadService(redis_client, settings)
    await load_service.set_load(cpu=0.98, memory=0.95)
    limiter = RateLimiterService(redis_client, load_service=load_service, settings=settings)

    decisions = [
        await limiter.evaluate("premium-1", UserType.premium, "/api/login")
        for _ in range(50)
    ]

    assert sum(decision.allowed for decision in decisions) >= 45


async def test_burst_detection_reduces_allocation(redis_client, settings):
    limiter = RateLimiterService(redis_client, settings=settings)

    calm = limiter._dynamic_policy(
        UserType.free, ApiPriority.normal, LoadState(cpu=0.2, memory=0.2), 0, 0.0
    )
    burst = limiter._dynamic_policy(
        UserType.free, ApiPriority.normal, LoadState(cpu=0.2, memory=0.2), 12, 0.0
    )

    assert burst[0] < calm[0]
    assert "burst detected" in burst[2]


async def test_multiple_users_have_isolated_buckets(redis_client, settings):
    limiter = RateLimiterService(redis_client, settings=settings)

    for _ in range(15):
        await limiter.evaluate("user-a", UserType.free, "/api/search")

    decision_b = await limiter.evaluate("user-b", UserType.free, "/api/search")

    assert decision_b.allowed is True
    assert decision_b.tokens_remaining > 0
