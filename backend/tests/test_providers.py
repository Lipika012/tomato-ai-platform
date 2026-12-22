from backend.app.providers.openai_provider import OpenAIProvider
from backend.app.providers.gemini_provider import GeminiProvider


def test_openai_provider_name():
    provider = OpenAIProvider()
    assert provider.provider_name == "openai"


def test_openai_model_detection():
    provider = OpenAIProvider()

    assert provider.supports_model("gpt-4o-mini")
    assert provider.supports_model("gpt-4o")
    assert not provider.supports_model("gemini-2.5-flash")


def test_gemini_provider_name():
    provider = GeminiProvider()
    assert provider.provider_name == "gemini"


def test_gemini_model_detection():
    provider = GeminiProvider()

    assert provider.supports_model("gemini-2.5-flash")
    assert not provider.supports_model("gpt-4o-mini")