from sqlalchemy import create_engine

from backend.app.config import settings
from backend.app.database.base import Base
from backend.app.database.models import Team


engine = create_engine(settings.database_url)


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("Database tables created successfully.")


if __name__ == "__main__":
    create_tables()