from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI

from backend.app.config import settings
from backend.app.gateway.schemas import ChatCompletionRequest
from backend.app.providers.base import BaseLLMProvider


class OpenAIProvider(BaseLLMProvider):
    provider_name = "openai"

    def supports_model(self, model: str) -> bool:
        return model.startswith(("gpt-", "o1", "o3", "o4"))

    def _get_client(self) -> AsyncOpenAI:
        if not settings.openai_api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not configured."
            )

        return AsyncOpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.request_timeout_seconds,
        )

    async def generate(
        self,
        request: ChatCompletionRequest,
    ) -> dict[str, Any]:

        client = self._get_client()

        payload = request.model_dump(
            exclude_none=True,
            exclude={"stream"},
        )

        response = await client.chat.completions.create(
            **payload,
            stream=False,
        )

        return response.model_dump(exclude_none=True)

    async def generate_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[dict[str, Any]]:

        client = self._get_client()

        payload = request.model_dump(
            exclude_none=True,
        )

        stream = await client.chat.completions.create(
            **payload,
            stream=True,
        )

        async for chunk in stream:
            yield chunk.model_dump(exclude_none=True)