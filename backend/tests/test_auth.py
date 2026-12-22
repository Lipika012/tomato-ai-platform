
from fastapi import HTTPException
import pytest

from backend.app.gateway.auth import (
    hash_api_key,
    create_api_key,
    register_team,
    authenticate_team,
)
from backend.app.database.session import SessionLocal
from backend.app.database.models import Team

def test_api_key_hashing():
    key = "tomato_test_key"

    assert hash_api_key(key) == hash_api_key(key)
    assert hash_api_key(key) != hash_api_key("different_key")

def test_api_key_generation():
    key = create_api_key()

    assert key.startswith("tomato_")
    assert len(key) > 30

@pytest.mark.asyncio
async def test_register_and_authenticate_team():
    team_id = "test-auth-team"
    key = create_api_key()

    db = SessionLocal()

    try:
        # Remove an old test record if present
        old_team = db.get(Team, team_id)

        if old_team:
            db.delete(old_team)
            db.commit()

        # Register the team
        register_team(
            team_id=team_id,
            name="Authentication Test Team",
            api_key=key,
        )

        # Verify the API key is stored as a hash
        stored_team = db.get(Team, team_id)

        assert stored_team is not None
        assert stored_team.api_key_hash == hash_api_key(key)
        assert stored_team.api_key_hash != key

        # Verify authentication
        result = await authenticate_team(
            authorization=f"Bearer {key}"
        )

        assert result == team_id

    finally:
        # Clean up test record
        team = db.get(Team, team_id)

        if team:
            db.delete(team)
            db.commit()

        db.close()

@pytest.mark.asyncio
async def test_missing_api_key():
    with pytest.raises(HTTPException) as error:
        await authenticate_team(authorization=None)

    assert error.value.status_code == 401

@pytest.mark.asyncio
async def test_invalid_api_key():
    with pytest.raises(HTTPException) as error:
        await authenticate_team(
            authorization="Bearer invalid_key"
        )

    assert error.value.status_code == 401

@pytest.mark.asyncio
async def test_inactive_team_cannot_authenticate():
    team_id = "inactive-auth-team"
    key = create_api_key()

    db = SessionLocal()

    try:
        old_team = db.get(Team, team_id)

        if old_team:
            db.delete(old_team)
            db.commit()

        register_team(
            team_id=team_id,
            name="Inactive Test Team",
            api_key=key,
        )

        team = db.get(Team, team_id)
        team.is_active = False
        db.commit()

        with pytest.raises(HTTPException) as error:
            await authenticate_team(
                authorization=f"Bearer {key}"
            )

        assert error.value.status_code == 401
        assert error.value.detail == "Invalid API key."

    finally:
        team = db.get(Team, team_id)

        if team:
            db.delete(team)
            db.commit()

        db.close()
