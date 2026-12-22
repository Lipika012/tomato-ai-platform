
import pytest
from fastapi.testclient import TestClient

from backend.app.gateway.auth import register_team
from backend.app.database.session import SessionLocal
from backend.app.database.models import Team
from backend.app.main import app, provider_registry


client = TestClient(app)

TEST_TEAM_ID = "gateway-test-team"
TEST_API_KEY = "tomato_gateway_test_key"


@pytest.fixture
def test_team():
    # Remove an existing test record before registration
    db = SessionLocal()

    try:
        existing = db.get(Team, TEST_TEAM_ID)

        if existing:
            db.delete(existing)
            db.commit()
    finally:
        db.close()

    register_team(
        team_id=TEST_TEAM_ID,
        name="Gateway Test Team",
        api_key=TEST_API_KEY,
    )

    yield

    # Clean up after the test
    db = SessionLocal()

    try:
        team = db.get(Team, TEST_TEAM_ID)

        if team:
            db.delete(team)
            db.commit()
    finally:
        db.close()


class MockProvider:
    provider_name = "mock"

    async def generate(self, request):
        return {
            "id": "chatcmpl-test",
            "object": "chat.completion",
            "model": request.model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "Hello from mock provider",
                    },
                    "finish_reason": "stop",
                }
            ],
        }


def test_chat_completion_success(monkeypatch, test_team):
    monkeypatch.setattr(
        provider_registry,
        "get_provider",
        lambda model: MockProvider(),
    )

    response = client.post(
        "/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {TEST_API_KEY}"
        },
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
        },
    )

    assert response.status_code == 200
    assert response.json()["choices"][0]["message"]["content"] == (
        "Hello from mock provider"
    )


def test_unknown_model(test_team):
    response = client.post(
        "/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {TEST_API_KEY}"
        },
        json={
            "model": "unknown-model",
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
        },
    )

    assert response.status_code == 400
    assert "No provider supports" in response.json()["detail"]


def test_chat_completion_streaming(monkeypatch, test_team):

    class MockStreamingProvider:
        provider_name = "mock"

        async def generate_stream(self, request):
            yield {
                "id": "chatcmpl-test",
                "object": "chat.completion.chunk",
                "choices": [
                    {
                        "index": 0,
                        "delta": {"content": "Hello"},
                        "finish_reason": None,
                    }
                ],
            }

    monkeypatch.setattr(
        provider_registry,
        "get_provider",
        lambda model: MockStreamingProvider(),
    )

    response = client.post(
        "/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {TEST_API_KEY}"
        },
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
            "stream": True,
        },
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "text/event-stream"
    )
    assert "data: " in response.text
    assert "Hello" in response.text
    assert "data: [DONE]" in response.text


def test_chat_completion_without_api_key():
    response = client.post(
        "/v1/chat/completions",
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Missing API key."


def test_chat_completion_with_invalid_api_key():
    response = client.post(
        "/v1/chat/completions",
        headers={
            "Authorization": "Bearer invalid_key"
        },
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid API key."

    assert response.json()["detail"] == "Invalid API key."