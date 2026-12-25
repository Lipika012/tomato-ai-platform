
import uuid

import pytest

from backend.app.gateway.rate_limit import (
    check_rate_limit,
    RateLimitExceededError,
    redis_client,
)


@pytest.fixture
def team_id():
    test_team_id = f"test-rate-{uuid.uuid4().hex}"

    yield test_team_id

    redis_client.delete(f"rate_limit:{test_team_id}")


def test_allows_requests_within_limit(team_id):
    result = check_rate_limit(team_id, requests_per_minute=5)

    assert result["allowed"] is True
    assert result["remaining"] == 4


def test_rejects_requests_exceeding_limit(team_id):
    for _ in range(3):
        check_rate_limit(team_id, requests_per_minute=3)

    with pytest.raises(RateLimitExceededError) as error:
        check_rate_limit(team_id, requests_per_minute=3)

    assert error.value.limit == 3
    assert error.value.retry_after > 0


def test_tracks_remaining_requests(team_id):
    first = check_rate_limit(team_id, requests_per_minute=5)
    second = check_rate_limit(team_id, requests_per_minute=5)

    assert first["remaining"] == 4
    assert second["remaining"] == 3


def test_separates_team_limits(team_id):
    another_team = f"{team_id}-another"

    try:
        for _ in range(3):
            check_rate_limit(team_id, requests_per_minute=3)

        result = check_rate_limit(another_team, requests_per_minute=3)

        assert result["allowed"] is True
        assert result["remaining"] == 2

    finally:
        redis_client.delete(f"rate_limit:{another_team}")


def test_rejects_zero_limit(team_id):
    with pytest.raises(ValueError, match="greater than zero"):
        check_rate_limit(team_id, requests_per_minute=0)


def test_rejects_negative_limit(team_id):
    with pytest.raises(ValueError, match="greater than zero"):
        check_rate_limit(team_id, requests_per_minute=-1)
