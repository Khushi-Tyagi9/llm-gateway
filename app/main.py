import os
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from typing import Dict, Any, AsyncGenerator
from prometheus_fastapi_instrumentator import Instrumentator

from app.core.config import settings
from app.core.auth import authenticate_team
from app.models.schema import ChatCompletionRequest, ChatCompletionResponse
from app.providers.groq import GroqProvider
from app.providers.ollama import OllamaProvider
from app.services.enrichment import enrich_request
from app.services.rate_limiter import check_rate_limit, get_current_rpm_usage # Updated import
from app.services.budget import check_budget, record_usage, get_team_spend # Updated import
from app.services.circuit_breaker import is_circuit_open, record_provider_failure, record_provider_success

app = FastAPI(
    title="LLM Gateway",
    description="Enterprise-grade resilient LLM Gateway with multi-provider routing",
    version="1.0.0"
)
Instrumentator().instrument(app).expose(app, endpoint="/metrics", include_in_schema=False)

groq_provider = GroqProvider(api_key=settings.GROQ_API_KEY)
ollama_provider = OllamaProvider(base_url=settings.OLLAMA_BASE_URL)

def resolve_provider(model_name: str):
    if model_name.startswith("ollama") or model_name in ["llama3", "mistral", "phi3"]:
        return ollama_provider
    else:
        return groq_provider

async def sse_stream_generator(stream: AsyncGenerator[str, None]):
    async for chunk in stream:
        yield f"{chunk}\n\n"

@app.get("/health")
async def health_check():
    return {"status": "healthy", "service": settings.PROJECT_NAME}

# --- NEW ADMIN API ROUTE ---
@app.get("/v1/admin/teams/{team_id}/usage")
async def get_team_usage(team_id: str):
    """Admin endpoint to view real-time API usage and spend for a specific team."""
    spend = await get_team_spend(team_id)
    rpm_usage = await get_current_rpm_usage(team_id)
    
    return {
        "team_id": team_id,
        "current_daily_spend_usd": round(spend, 6),
        "current_rpm_usage": rpm_usage
    }
@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    team: Dict[str, Any] = Depends(authenticate_team)
):
    if request.model not in team["allowed_models"]:
        raise HTTPException(status_code=403, detail="Model not allowed.")

    await check_rate_limit(team["id"], team.get("rate_limit_rpm", 60))
    await check_budget(team["id"], team.get("daily_budget_usd", 0.0))

    enriched_req = enrich_request(request, team)
    primary_provider = resolve_provider(enriched_req.model)
    
    # Check if primary provider's circuit is open
    circuit_open = await is_circuit_open(primary_provider.provider_name)

    try:
        if circuit_open:
            raise Exception(f"Circuit breaker is OPEN for {primary_provider.provider_name}")

        if enriched_req.stream:
            raw_stream = primary_provider.chat_complete_stream(enriched_req)
            await record_provider_success(primary_provider.provider_name)
            return StreamingResponse(sse_stream_generator(raw_stream), media_type="text/event-stream")
        else:
            response = await primary_provider.chat_complete(enriched_req)
            await record_provider_success(primary_provider.provider_name)
            await record_usage(team["id"], response.model, response.usage.prompt_tokens, response.usage.completion_tokens)
            return response

    except Exception as primary_error:
        # Record failure towards circuit breaker trip threshold
        await record_provider_failure(primary_provider.provider_name)
        
        fallback_model = team.get("fallback_model")
        if not fallback_model or fallback_model == enriched_req.model:
            raise HTTPException(status_code=500, detail=f"Primary failed: {str(primary_error)}")

        print(f"Triggering fallback to [{fallback_model}] due to: {str(primary_error)}")
        
        fallback_req = enriched_req.model_copy(update={"model": fallback_model})
        fallback_provider = resolve_provider(fallback_model)

        try:
            if fallback_req.stream:
                raw_stream = fallback_provider.chat_complete_stream(fallback_req)
                return StreamingResponse(sse_stream_generator(raw_stream), media_type="text/event-stream")
            else:
                response = await fallback_provider.chat_complete(fallback_req)
                return response
        except Exception as fallback_error:
            raise HTTPException(status_code=500, detail=f"Both primary and fallback failed.")