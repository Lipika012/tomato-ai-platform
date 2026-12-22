
import hashlib
import secrets

from fastapi import Header, HTTPException

from backend.app.database.session import SessionLocal
from backend.app.database.models import Team


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(
        api_key.encode("utf-8")
    ).hexdigest()


def create_api_key() -> str:
    return "tomato_" + secrets.token_urlsafe(32)


def register_team(
    team_id: str,
    name: str,
    api_key: str,
):
    db = SessionLocal()

    try:
        existing_team = db.get(Team, team_id)

        if existing_team:
            raise ValueError("Team ID already exists.")

        team = Team(
            team_id=team_id,
            name=name,
            api_key_hash=hash_api_key(api_key),
            is_active=True,
        )

        db.add(team)
        db.commit()

        return team_id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


async def authenticate_team(
    authorization: str | None = Header(default=None),
):
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Missing API key.",
        )

    scheme, _, api_key = authorization.partition(" ")

    if scheme.lower() != "bearer" or not api_key:
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization format.",
        )

    key_hash = hash_api_key(api_key)

    db = SessionLocal()

    try:
        team = (
            db.query(Team)
            .filter(Team.api_key_hash == key_hash)
            .first()
        )

        if not team or not team.is_active:
            raise HTTPException(
                status_code=401,
                detail="Invalid API key.",
            )

        return team.team_id

    finally:
        db.close()
