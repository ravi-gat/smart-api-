from fastapi import Depends, Header, HTTPException, Request, status
import redis.asyncio as redis

from app.models.rate_limit import UserType
from app.services.load import LoadService
from app.services.metrics import MetricsService
from app.services.rate_limiter import RateLimiterService
from app.services.traffic_predictor import TrafficPredictor
from app.utils.redis import get_redis


async def get_user_id(x_user_id: str | None = Header(default=None)) -> str:
    if not x_user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="X-User-Id header is required")
    return x_user_id


async def get_user_type(x_user_type: UserType = Header(default=UserType.free)) -> UserType:
    return x_user_type


async def get_load_service(redis_client: redis.Redis = Depends(get_redis)) -> LoadService:
    return LoadService(redis_client)


async def get_metrics_service(redis_client: redis.Redis = Depends(get_redis)) -> MetricsService:
    return MetricsService(redis_client)


async def get_rate_limiter(
    request: Request,
    redis_client: redis.Redis = Depends(get_redis),
) -> RateLimiterService:
    return RateLimiterService(
        redis_client,
        load_service=LoadService(redis_client),
        predictor=TrafficPredictor(redis_client),
        metrics=MetricsService(redis_client),
    )
