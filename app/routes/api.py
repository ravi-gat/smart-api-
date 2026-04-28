from fastapi import APIRouter, Depends, Request, Response

from app.dependencies import get_rate_limiter, get_user_id, get_user_type
from app.models.rate_limit import ErrorResponse, GatewayResponse, UserType
from app.services.rate_limiter import RateLimiterService

router = APIRouter(prefix="/api", tags=["gateway"])


async def _gateway(
    request: Request,
    response: Response,
    user_id: str,
    user_type: UserType,
    limiter: RateLimiterService,
) -> GatewayResponse | ErrorResponse:
    decision = await limiter.evaluate(user_id=user_id, user_type=user_type, route=request.url.path)
    if not decision.allowed:
        response.status_code = 429
        response.headers["Retry-After"] = str(decision.retry_after)
        return ErrorResponse(reason=decision.reason)

    return GatewayResponse(
        route=decision.route,
        user_id=user_id,
        user_type=user_type,
        priority=decision.api_priority,
        allocation={
            "tokens_remaining": round(decision.tokens_remaining, 2),
            "dynamic_refill_rate": round(decision.dynamic_refill_rate, 2),
            "dynamic_capacity": round(decision.dynamic_capacity, 2),
            "load": decision.load.model_dump(),
            "burst_score": decision.burst_score,
            "predicted_pressure": round(decision.predicted_pressure, 3),
            "reason": decision.metadata.get("policy_reason"),
        },
    )


@router.post("/login", response_model=GatewayResponse | ErrorResponse)
async def login(
    request: Request,
    response: Response,
    user_id: str = Depends(get_user_id),
    user_type: UserType = Depends(get_user_type),
    limiter: RateLimiterService = Depends(get_rate_limiter),
) -> GatewayResponse | ErrorResponse:
    return await _gateway(request, response, user_id, user_type, limiter)


@router.get("/search", response_model=GatewayResponse | ErrorResponse)
async def search(
    request: Request,
    response: Response,
    user_id: str = Depends(get_user_id),
    user_type: UserType = Depends(get_user_type),
    limiter: RateLimiterService = Depends(get_rate_limiter),
) -> GatewayResponse | ErrorResponse:
    return await _gateway(request, response, user_id, user_type, limiter)


@router.post("/analytics", response_model=GatewayResponse | ErrorResponse)
async def analytics(
    request: Request,
    response: Response,
    user_id: str = Depends(get_user_id),
    user_type: UserType = Depends(get_user_type),
    limiter: RateLimiterService = Depends(get_rate_limiter),
) -> GatewayResponse | ErrorResponse:
    return await _gateway(request, response, user_id, user_type, limiter)


@router.post("/payment", response_model=GatewayResponse | ErrorResponse)
async def payment(
    request: Request,
    response: Response,
    user_id: str = Depends(get_user_id),
    user_type: UserType = Depends(get_user_type),
    limiter: RateLimiterService = Depends(get_rate_limiter),
) -> GatewayResponse | ErrorResponse:
    return await _gateway(request, response, user_id, user_type, limiter)
