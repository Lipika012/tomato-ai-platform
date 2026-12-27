import hashlib
import json
import time
from datetime import datetime, timedelta, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import select, delete

from backend.app.config import settings
from backend.app.database.models import SemanticCacheEntry
from backend.app.database.session import SessionLocal

def get_prompt_hash(messages: list) -> str:
    serialized = json.dumps(messages, sort_keys=True)
    return hashlib.sha256(serialized.encode()).hexdigest()

class SemanticCacheService:
    def __init__(self, db_session):
        self.db = db_session
        self.enabled = settings.semantic_cache_enabled
        self.threshold = settings.semantic_cache_threshold
        self.ttl = settings.semantic_cache_ttl_seconds

    def get_cached_response(self, team_id: str, prompt_messages: list, embedding: list[float]):
        if not self.enabled:
            return None

        # Search for high-similarity entries within TTL
        # In a real impl, this would use vector similarity search (e.g., <-> operator in pgvector)
        # Simplified: check for exact hash match or similarity in next steps
        prompt_hash = get_prompt_hash(prompt_messages)

        stmt = select(SemanticCacheEntry).filter(
            SemanticCacheEntry.team_id == team_id,
            SemanticCacheEntry.prompt_hash == prompt_hash,
            SemanticCacheEntry.expires_at > datetime.now(timezone.utc)
        )

        entry = self.db.execute(stmt).scalar_one_or_none()
        if entry:
            return json.loads(entry.response_json)
        return None

    def store_response(self, team_id: str, prompt_messages: list, embedding: list[float], response: dict):
        if not self.enabled:
            return

        prompt_hash = get_prompt_hash(prompt_messages)
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=self.ttl)

        entry = SemanticCacheEntry(
            team_id=team_id,
            prompt_hash=prompt_hash,
            embedding=embedding,
            response_json=json.dumps(response),
            expires_at=expires_at
        )
        self.db.add(entry)
        self.db.commit()
