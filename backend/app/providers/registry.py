from backend.app.providers.base import BaseLLMProvider
from backend.app.providers.openai_provider import OpenAIProvider
from backend.app.providers.gemini_provider import GeminiProvider


class ProviderRegistry:
    def __init__(self):
        self.providers: list[BaseLLMProvider] = [
            OpenAIProvider(),
            GeminiProvider(),
        ]

    def get_provider(self, model: str) -> BaseLLMProvider:
        for provider in self.providers:
            if provider.supports_model(model):
                return provider

        raise ValueError(
            f"No provider supports the requested model: {model}"
        )


provider_registry = ProviderRegistry()