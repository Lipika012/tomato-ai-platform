import json

from fastapi import FastAPI, HTTPException, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import create_engine, text
from redis import Redis

from backend.app.config import settings
from backend.app.gateway.schemas import ChatCompletionRequest
from backend.app.providers.registry import provider_registry
from backend.app.gateway.auth import authenticate_team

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
@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    team_id: str = Depends(authenticate_team),
):
    # Select provider based on requested model
    try:
        provider = provider_registry.get_provider(request.model)
    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    # Handle non-streaming response
    if not request.stream:
        try:
            return await provider.generate(request)

        except RuntimeError:
            raise HTTPException(
                status_code=503,
                detail="LLM provider is not configured.",
            )

        except Exception:
            raise HTTPException(
                status_code=502,
                detail="LLM provider request failed.",
            )

    # Handle streaming response
    async def stream_response():
        try:
            async for chunk in provider.generate_stream(request):
                yield f"data: {json.dumps(chunk)}\n\n"

            yield "data: [DONE]\n\n"

        except Exception:
            error = {
                "error": {
                    "message": "LLM streaming request failed.",
                    "type": "provider_error",
                }
            }
            yield f"data: {json.dumps(error)}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        stream_response(),
        media_type="text/event-stream",
    )