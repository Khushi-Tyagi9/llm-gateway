import time
from fastapi import HTTPException
from app.core.redis import get_redis

async def check_rate_limit(team_id: str, rate_limit_rpm: int):
    """
    Enforces per-team Requests Per Minute (RPM) using a Redis sliding window / token bucket.
    """
    redis = await get_redis()
    current_minute = int(time.time() // 60)
    redis_key = f"rate_limit:{team_id}:{current_minute}"

    # Increment request count for the current minute
    request_count = await redis.incr(redis_key)

    # Set expiry on new keys (ttl of 60 seconds)
    if request_count == 1:
        await redis.expire(redis_key, 60)

    # Check if request limit exceeded
    if request_count > rate_limit_rpm:
        ttl = await redis.ttl(redis_key)
        retry_after = ttl if ttl > 0 else 60
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded for team '{team_id}'. Allowed: {rate_limit_rpm} RPM.",
            headers={"Retry-After": str(retry_after)}
        )  # <-- This closing parenthesis was missing!

async def get_current_rpm_usage(team_id: str) -> int:
    """Fetches the current number of requests made in the current minute."""
    redis = await get_redis()
    current_minute = int(time.time() // 60)
    redis_key = f"rate_limit:{team_id}:{current_minute}"
    
    count = await redis.get(redis_key)
    return int(count) if count else 0