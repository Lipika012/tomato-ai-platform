
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from backend.app.config import settings
from backend.app.database.models import Team, UsageRecord
from backend.app.database.session import SessionLocal
from backend.app.gateway.auth import register_team
from backend.app.gateway.rate_limit import redis_client
from backend.app.main import app, provider_registry


client = TestClient(app)

TEST_TEAM_ID = "gateway-test-team"
TEST_API_KEY = "tomato_gateway_test_key"

SECOND_TEAM_ID = "gateway-second-test-team"
SECOND_API_KEY = "tomato_gateway_second_test_key"


@pytest.fixture(autouse=True)
def configure_test_pricing(monkeypatch):
    """Use deterministic test-only pricing."""
    monkeypatch.setattr(
        settings,
        "openai_gpt_4o_mini_input_usd_per_1m",
        Decimal("0.15"),
    )
    monkeypatch.setattr(
        settings,
        "openai_gpt_4o_mini_output_usd_per_1m",
        Decimal("0.60"),
    )
    monkeypatch.setattr(
        settings,
        "usd_to_inr",
        Decimal("85"),
    )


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
            "usage": {
                "prompt_tokens": 10,
                "completion_tokens": 5,
                "total_tokens": 15,
            },
        }


def cleanup_team(team_id):
    """Delete usage records before deleting their parent team."""
    db = SessionLocal()

    try:
        db.query(UsageRecord).filter(
            UsageRecord.team_id == team_id
        ).delete(synchronize_session=False)

        team = db.get(Team, team_id)

        if team:
            db.delete(team)

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


@pytest.fixture
def test_team():
    redis_client.delete(f"rate_limit:{TEST_TEAM_ID}")

    cleanup_team(TEST_TEAM_ID)

    register_team(
        team_id=TEST_TEAM_ID,
        name="Gateway Test Team",
        api_key=TEST_API_KEY,
    )

    yield

    redis_client.delete(f"rate_limit:{TEST_TEAM_ID}")
    cleanup_team(TEST_TEAM_ID)


def set_team_rpm(team_id, rpm):
    db = SessionLocal()

    try:
        team = db.get(Team, team_id)

        if not team:
            raise ValueError(f"Team not found: {team_id}")

        team.requests_per_minute = rpm
        db.commit()

    finally:
        db.close()


def make_chat_request(api_key):
    return client.post(
        "/v1/chat/completions",
        headers={
            "Authorization": f"Bearer {api_key}"
        },
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "user", "content": "Hello"}
            ],
        },
    )


def test_chat_completion_success(monkeypatch, test_team):
    monkeypatch.setattr(
        provider_registry,
        "get_provider",
        lambda model: MockProvider(),
    )

    response = make_chat_request(TEST_API_KEY)

    assert response.status_code == 200

    response_data = response.json()

    assert (
        response_data["choices"][0]["message"]["content"]
        == "Hello from mock provider"
    )

    assert response_data["usage"]["total_tokens"] == 15

    # Verify that budget reservation was settled.
    db = SessionLocal()

    try:
        team = db.get(Team, TEST_TEAM_ID)

        assert team.tokens_used == 15
        assert team.tokens_reserved == 0
        assert team.spend_reserved_inr == Decimal("0.000000")
        assert team.monthly_spend_inr > 0

        usage = (
            db.query(UsageRecord)
            .filter(UsageRecord.team_id == TEST_TEAM_ID)
            .one()
        )

        assert usage.prompt_tokens == 10
        assert usage.completion_tokens == 5
        assert usage.total_tokens == 15
        assert usage.status == "success"

    finally:
        db.close()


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


def test_chat_completion_returns_429_when_limit_exceeded(
    monkeypatch,
    test_team,
):
    monkeypatch.setattr(
        provider_registry,
        "get_provider",
        lambda model: MockProvider(),
    )

    set_team_rpm(TEST_TEAM_ID, 1)

    first_response = make_chat_request(TEST_API_KEY)

    assert first_response.status_code == 200

    second_response = make_chat_request(TEST_API_KEY)

    assert second_response.status_code == 429
    assert "Retry-After" in second_response.headers
    assert second_response.json()["detail"] == (
        "Requests per minute limit exceeded."
    )


def test_different_teams_have_independent_api_limits(
    monkeypatch,
    test_team,
):
    monkeypatch.setattr(
        provider_registry,
        "get_provider",
        lambda model: MockProvider(),
    )

    redis_client.delete(f"rate_limit:{SECOND_TEAM_ID}")
    cleanup_team(SECOND_TEAM_ID)

    try:
        register_team(
            team_id=SECOND_TEAM_ID,
            name="Second Gateway Test Team",
            api_key=SECOND_API_KEY,
        )

        set_team_rpm(TEST_TEAM_ID, 1)
        set_team_rpm(SECOND_TEAM_ID, 1)

        first_team_response = make_chat_request(TEST_API_KEY)
        second_team_response = make_chat_request(SECOND_API_KEY)

        assert first_team_response.status_code == 200
        assert second_team_response.status_code == 200

    finally:
        redis_client.delete(f"rate_limit:{SECOND_TEAM_ID}")
        cleanup_team(SECOND_TEAM_ID)
