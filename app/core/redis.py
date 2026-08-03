import redis.asyncio as redis
from app.core.config import settings

# Global async Redis pool instance
redis_client: redis.Redis = None

async def get_redis() -> redis.Redis:
    """Returns or initializes the async Redis client."""
    global redis_client
    if redis_client is None:
        redis_client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            decode_responses=True
        )
    return redis_client

async def close_redis():
    """Closes Redis connection on shutdown."""
    global redis_client
    if redis_client:
        await redis_client.close()