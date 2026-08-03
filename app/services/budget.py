import time
from fastapi import HTTPException
from app.core.redis import get_redis

# Example pricing per 1,000,000 tokens (Approximate Groq/OpenAI rates)
MODEL_PRICING = {
    "llama-3.3-70b-versatile": {"prompt": 0.59, "completion": 0.79},
    "llama3": {"prompt": 0.0, "completion": 0.0},  # Local Ollama is free!
}

async def get_team_spend(team_id: str) -> float:
    """Retrieves the current daily spend for a team from Redis."""
    redis = await get_redis()
    date_str = time.strftime("%Y-%m-%d")
    key = f"spend:{team_id}:{date_str}"
    
    spend = await redis.get(key)
    return float(spend) if spend else 0.0

async def check_budget(team_id: str, daily_budget: float):
    """Blocks the request with a 402 Payment Required if budget is exceeded."""
    if daily_budget <= 0:
        return  # No budget limit set

    spend = await get_team_spend(team_id)
    if spend >= daily_budget:
        raise HTTPException(
            status_code=402,
            detail=f"Team '{team_id}' has exhausted its daily budget of ${daily_budget:.2f}. Current spend: ${spend:.4f}."
        )

async def record_usage(team_id: str, model: str, prompt_tokens: int, completion_tokens: int):
    """Calculates the cost of a request and adds it to the daily Redis tracker."""
    pricing = MODEL_PRICING.get(model, {"prompt": 0.0, "completion": 0.0})
    
    # Calculate dollar cost
    prompt_cost = (prompt_tokens / 1_000_000) * pricing["prompt"]
    completion_cost = (completion_tokens / 1_000_000) * pricing["completion"]
    total_cost = prompt_cost + completion_cost
    
    if total_cost > 0:
        redis = await get_redis()
        date_str = time.strftime("%Y-%m-%d")
        key = f"spend:{team_id}:{date_str}"
        
        # Atomically increment the float value in Redis
        await redis.incrbyfloat(key, total_cost)
        
        # Set expiry to 24 hours (86400 seconds) if it's a newly created key
        ttl = await redis.ttl(key)
        if ttl == -1:
            await redis.expire(key, 86400)