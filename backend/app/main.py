from fastapi import FastAPI, HTTPException
from sqlalchemy import create_engine, text
from redis import Redis

from backend.app.config import settings


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
)

# Database and Redis connections
engine = create_engine(settings.database_url)

redis_client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=3,
)


@app.get("/")
def root():
    return {
        "message": "Tomato AI Platform API is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": settings.app_name,
        "environment": settings.app_env,
    }


@app.get("/health/ready")
def readiness_check():
    services = {}

    # Check PostgreSQL
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        services["postgresql"] = "healthy"
    except Exception:
        services["postgresql"] = "unhealthy"

    # Check Redis
    try:
        redis_client.ping()
        services["redis"] = "healthy"
    except Exception:
        services["redis"] = "unhealthy"

    all_healthy = all(
        status == "healthy"
        for status in services.values()
    )

    if not all_healthy:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "services": services,
            },
        )

    return {
        "status": "ready",
        "services": services,
    }