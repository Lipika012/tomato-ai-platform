from sqlalchemy import create_engine, text

from backend.app.config import settings
from backend.app.database.base import Base
from backend.app.database.models import Team, UsageRecord, SemanticCacheEntry


engine = create_engine(settings.database_url)


def create_tables():
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))

    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully with pgvector extension.")


if __name__ == "__main__":
    create_tables()
