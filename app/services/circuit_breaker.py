import time
from app.core.redis import get_redis

FAILURE_THRESHOLD = 3      # Open circuit after 3 consecutive failures
COOLDOWN_PERIOD = 30       # Seconds to wait before testing the provider again

async def is_circuit_open(provider_name: str) -> bool:
    """Checks if the circuit breaker for a provider is currently open."""
    redis = await get_redis()
    state_key = f"circuit:{provider_name}:state"
    cooldown_key = f"circuit:{provider_name}:cooldown"

    state = await redis.get(state_key)
    
    if state == "OPEN":
        # Check if cooldown has expired
        cooldown_active = await redis.get(cooldown_key)
        if not cooldown_active:
            # Transition to HALF-OPEN: allow one test request through
            await redis.set(state_key, "HALF-OPEN")
            return False
        return True
        
    return False

async def record_provider_failure(provider_name: str):
    """Records a provider failure and opens the circuit if threshold is reached."""
    redis = await get_redis()
    fail_count_key = f"circuit:{provider_name}:failures"
    state_key = f"circuit:{provider_name}:state"
    cooldown_key = f"circuit:{provider_name}:cooldown"

    failures = await redis.incr(fail_count_key)
    await redis.expire(fail_count_key, 60) # Reset failure count window

    if failures >= FAILURE_THRESHOLD:
        print(f" CIRCUIT BREAKER OPENED for provider: {provider_name} due to {failures} consecutive failures.")
        await redis.set(state_key, "OPEN")
        await redis.set(cooldown_key, "locked", ex=COOLDOWN_PERIOD)

async def record_provider_success(provider_name: str):
    """Resets the circuit breaker state upon a successful request."""
    redis = await get_redis()
    fail_count_key = f"circuit:{provider_name}:failures"
    state_key = f"circuit:{provider_name}:state"
    cooldown_key = f"circuit:{provider_name}:cooldown"

    state = await redis.get(state_key)
    if state in ["OPEN", "HALF-OPEN"]:
        print(f"✅ CIRCUIT BREAKER CLOSED for provider: {provider_name}. Service recovered.")
        
    await redis.delete(fail_count_key, state_key, cooldown_key)