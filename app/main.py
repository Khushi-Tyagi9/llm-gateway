import os
from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from typing import Dict, Any, AsyncGenerator

from app.core.config import settings
from app.core.auth import authenticate_team
from app.models.schema import ChatCompletionRequest, ChatCompletionResponse
from app.providers.groq import GroqProvider
from app.providers.ollama import OllamaProvider
from app.services.enrichment import enrich_request

app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="High-performance async LLM Gateway with multi-provider routing."
)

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


@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    team: Dict[str, Any] = Depends(authenticate_team)
):
    # Enforce model permissions
    if request.model not in team["allowed_models"]:
        raise HTTPException(
            status_code=403,
            detail=f"Team '{team['name']}' is not authorized to use model '{request.model}'."
        )

    # Centralized Request Enrichment
    enriched_req = enrich_request(request, team)

    provider = resolve_provider(enriched_req.model)

    try:
        if enriched_req.stream:
            raw_stream = provider.chat_complete_stream(enriched_req)
            return StreamingResponse(
                sse_stream_generator(raw_stream),
                media_type="text/event-stream"
            )
        else:
            return await provider.chat_complete(enriched_req)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Gateway Error [{provider.provider_name}]: {str(e)}"
        )