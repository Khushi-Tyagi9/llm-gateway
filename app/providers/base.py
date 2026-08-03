from abc import ABC, abstractmethod
from typing import AsyncGenerator
from app.models.schema import ChatCompletionRequest, ChatCompletionResponse

class BaseLLMProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name of the provider (e.g., 'groq', 'ollama')."""
        pass

    @abstractmethod
    async def chat_complete(
        self, request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """Executes a standard non-streaming chat completion request."""
        pass

    @abstractmethod
    async def chat_complete_stream(
        self, request: ChatCompletionRequest
    ) -> AsyncGenerator[str, None]:
        """Executes a streaming chat completion request returning raw text chunks."""
        pass