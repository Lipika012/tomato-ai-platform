from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import Any

from backend.app.gateway.schemas import ChatCompletionRequest


class BaseLLMProvider(ABC):
    """Common interface for all LLM providers."""

    provider_name: str

    @abstractmethod
    async def generate(
        self,
        request: ChatCompletionRequest,
    ) -> dict[str, Any]:
        """Generate a non-streaming completion."""
        raise NotImplementedError

    @abstractmethod
    async def generate_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[dict[str, Any]]:
        """Generate streaming completion chunks."""
        raise NotImplementedError

    @abstractmethod
    def supports_model(self, model: str) -> bool:
        """Check whether this provider supports a model."""
        raise NotImplementedError