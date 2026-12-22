from collections.abc import AsyncIterator
from typing import Any
import time
import uuid

from google import genai
from google.genai import types

from backend.app.config import settings
from backend.app.gateway.schemas import ChatCompletionRequest
from backend.app.providers.base import BaseLLMProvider


class GeminiProvider(BaseLLMProvider):
    provider_name = "gemini"

    def supports_model(self, model: str) -> bool:
        return model.startswith("gemini-")

    def _get_client(self) -> genai.Client:
        if not settings.gemini_api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not configured."
            )

        return genai.Client(api_key=settings.gemini_api_key)

    def _build_payload(
        self,
        request: ChatCompletionRequest,
    ) -> tuple[list[types.Content], str | None, types.GenerateContentConfig]:

        if request.tools or request.tool_choice:
            raise NotImplementedError(
                "Gemini tool calling will be implemented in a later step."
            )

        if request.response_format:
            raise NotImplementedError(
                "Gemini structured output will be implemented separately."
            )

        contents = []
        system_messages = []

        for message in request.messages:
            if not isinstance(message.content, str):
                raise ValueError(
                    "Gemini provider currently supports text messages only."
                )

            if message.role in ("system", "developer"):
                system_messages.append(message.content)
                continue

            role = "model" if message.role == "assistant" else "user"

            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=message.content)],
                )
            )

        system_instruction = (
            "\n".join(system_messages) if system_messages else None
        )

        config = types.GenerateContentConfig(
            temperature=request.temperature,
            max_output_tokens=request.max_tokens,
            system_instruction=system_instruction,
        )

        return contents, system_instruction, config

    def _format_response(
        self,
        response: Any,
        model: str,
    ) -> dict[str, Any]:

        usage = response.usage_metadata

        return {
            "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response.text or "",
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": (
                    usage.prompt_token_count if usage else 0
                ),
                "completion_tokens": (
                    usage.candidates_token_count if usage else 0
                ),
                "total_tokens": (
                    usage.total_token_count if usage else 0
                ),
            },
        }

    async def generate(
        self,
        request: ChatCompletionRequest,
    ) -> dict[str, Any]:

        client = self._get_client()
        contents, _, config = self._build_payload(request)

        response = await client.aio.models.generate_content(
            model=request.model,
            contents=contents,
            config=config,
        )

        return self._format_response(response, request.model)

    async def generate_stream(
        self,
        request: ChatCompletionRequest,
    ) -> AsyncIterator[dict[str, Any]]:

        client = self._get_client()
        contents, _, config = self._build_payload(request)

        stream = await client.aio.models.generate_content_stream(
            model=request.model,
            contents=contents,
            config=config,
        )

        completion_id = f"chatcmpl-{uuid.uuid4().hex[:12]}"

        async for chunk in stream:
            yield {
                "id": completion_id,
                "object": "chat.completion.chunk",
                "created": int(time.time()),
                "model": request.model,
                "choices": [
                    {
                        "index": 0,
                        "delta": {
                            "content": chunk.text or ""
                        },
                        "finish_reason": None,
                    }
                ],
            }