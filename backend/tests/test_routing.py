
import pytest

from backend.app.providers.registry import ProviderRegistry


class FakeProvider:
    def __init__(self, name, models):
        self.provider_name = name
        self.models = models

    def supports_model(self, model):
        return model in self.models

    async def generate(self, request):
        return {"provider": self.provider_name}

    async def generate_stream(self, request):
        yield {"provider": self.provider_name}


def test_registry_selects_provider_for_supported_model():
    registry = ProviderRegistry()
    registry.providers = [
        FakeProvider("openai", ["gpt-4o-mini"]),
        FakeProvider("gemini", ["gemini-2.5-flash"]),
    ]

    provider = registry.get_provider("gpt-4o-mini")

    assert provider.provider_name == "openai"


def test_registry_selects_gemini_for_gemini_model():
    registry = ProviderRegistry()
    registry.providers = [
        FakeProvider("openai", ["gpt-4o-mini"]),
        FakeProvider("gemini", ["gemini-2.5-flash"]),
    ]

    provider = registry.get_provider("gemini-2.5-flash")

    assert provider.provider_name == "gemini"


def test_registry_rejects_unsupported_model():
    registry = ProviderRegistry()
    registry.providers = [
        FakeProvider("openai", ["gpt-4o-mini"]),
        FakeProvider("gemini", ["gemini-2.5-flash"]),
    ]

    with pytest.raises(ValueError, match="No provider supports"):
        registry.get_provider("unknown-model")
