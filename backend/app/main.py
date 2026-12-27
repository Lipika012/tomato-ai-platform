
from contextlib import asynccontextmanager
import json
import logging
import time
from decimal import Decimal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from redis import Redis
from sqlalchemy import create_engine, text

from backend.app.config import settings
from backend.app.database.init_db import create_tables
from backend.app.database.models import Team
from backend.app.database.session import SessionLocal
from backend.app.gateway.auth import authenticate_team
from backend.app.gateway.budgets import (
    BudgetExceededError,
    release_budget,
    reserve_budget,
)
from backend.app.gateway.pricing import (
    PricingNotConfiguredError,
    calculate_cost,
)
from backend.app.gateway.rate_limit import (
    RateLimitExceededError,
    check_rate_limit,
)
from backend.app.gateway.schemas import ChatCompletionRequest
from backend.app.gateway.usage import settle_budget_and_record_usage
from backend.app.providers.registry import provider_registry


logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        create_tables()
        logger.info("Database initialization completed during startup.")
    except Exception:
        logger.exception("Database initialization failed during startup.")
        raise
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


engine = create_engine(settings.database_url)

redis_client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=3,
)

# Safe default completion limit when the client does not specify max_tokens.
DEFAULT_MAX_COMPLETION_TOKENS = 1024


def get_team_rate_limit(team_id: str) -> int:
    """Retrieve the configured RPM limit for an authenticated team."""
    db = SessionLocal()

    try:
        team = db.query(Team).filter(
            Team.team_id == team_id
        ).first()

        if not team:
            raise HTTPException(
                status_code=401,
                detail="Authenticated team not found.",
            )

        return team.requests_per_minute

    finally:
        db.close()


def estimate_prompt_tokens(request: ChatCompletionRequest) -> int:
    """
    Estimate prompt tokens using approximately four characters per token.

    This is a budget reservation estimate, not exact tokenizer accounting.
    """
    serialized_messages = json.dumps(
        [
            message.model_dump(exclude_none=True)
            for message in request.messages
        ],
        ensure_ascii=False,
    )

    return max(1, (len(serialized_messages) + 3) // 4)


def release_reservation_safely(
    team_id: str,
    reserved_tokens: int,
    reserved_cost_inr: Decimal,
):
    """Release a reservation after a failed provider request."""
    release_budget(
        team_id=team_id,
        reserved_tokens=reserved_tokens,
        reserved_cost_inr=reserved_cost_inr,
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

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        services["postgresql"] = "healthy"

    except Exception:
        services["postgresql"] = "unhealthy"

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
    # Step 1: Enforce the authenticated team's RPM limit.
    try:
        rpm_limit = get_team_rate_limit(team_id)

        check_rate_limit(
            team_id=team_id,
            requests_per_minute=rpm_limit,
        )

    except RateLimitExceededError as error:
        raise HTTPException(
            status_code=429,
            detail=str(error),
            headers={
                "Retry-After": str(error.retry_after),
            },
        )

    except RuntimeError:
        raise HTTPException(
            status_code=503,
            detail="Rate limiting service unavailable.",
        )

    # Step 2: Resolve the requested provider.
    try:
        provider = provider_registry.get_provider(request.model)

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    # Step 3: Preserve existing SSE behavior.
    # Streaming usage accounting is not yet implemented because the
    # current provider adapters do not consistently expose final usage.
    if request.stream:

        async def stream_response():
            try:
                async for chunk in provider.generate_stream(request):
                    yield f"data: {json.dumps(chunk)}\n\n"

                yield "data: [DONE]\n\n"

            except Exception:
                logger.exception("LLM streaming request failed.")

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

    # Step 4: Determine the completion token limit.
    output_token_limit = (
        request.max_tokens
        if request.max_tokens is not None
        else DEFAULT_MAX_COMPLETION_TOKENS
    )

    # Apply the same limit to the actual provider request.
    effective_request = request.model_copy(
        update={"max_tokens": output_token_limit}
    )

    # Step 5: Estimate prompt usage and calculate reservation cost.
    estimated_prompt_tokens = estimate_prompt_tokens(request)

    reserved_tokens = (
        estimated_prompt_tokens + output_token_limit
    )

    try:
        estimated_cost = calculate_cost(
            model=request.model,
            prompt_tokens=estimated_prompt_tokens,
            completion_tokens=output_token_limit,
        )

    except PricingNotConfiguredError as error:
        raise HTTPException(
            status_code=503,
            detail=f"Budget pricing unavailable: {error}",
        )

    # Step 6: Reserve token and INR budgets before calling the provider.
    try:
        reserve_budget(
            team_id=team_id,
            estimated_tokens=reserved_tokens,
            estimated_cost_inr=estimated_cost.total_cost_inr,
        )

    except BudgetExceededError as error:
        raise HTTPException(
            status_code=429,
            detail=str(error),
        )

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error),
        )

    except Exception:
        logger.exception("Unable to reserve team budget.")

        raise HTTPException(
            status_code=503,
            detail="Unable to reserve team budget.",
        )

    # Step 7: Call the provider and measure latency.
    start_time = time.perf_counter()

    try:
        response = await provider.generate(effective_request)

    except RuntimeError:
        try:
            release_reservation_safely(
                team_id,
                reserved_tokens,
                estimated_cost.total_cost_inr,
            )

        except Exception:
            logger.exception("Budget reservation cleanup failed.")

            raise HTTPException(
                status_code=500,
                detail="Provider failed and budget reservation cleanup failed.",
            )

        raise HTTPException(
            status_code=503,
            detail="LLM provider is not configured.",
        )

    except Exception:
        try:
            release_reservation_safely(
                team_id,
                reserved_tokens,
                estimated_cost.total_cost_inr,
            )

        except Exception:
            logger.exception("Budget reservation cleanup failed.")

            raise HTTPException(
                status_code=500,
                detail="Provider failed and budget reservation cleanup failed.",
            )

        raise HTTPException(
            status_code=502,
            detail="LLM provider request failed.",
        )

    latency_ms = int(
        (time.perf_counter() - start_time) * 1000
    )

    # Step 8: Validate actual provider usage.
    usage = response.get("usage") if isinstance(response, dict) else None

    if not isinstance(usage, dict):
        try:
            release_reservation_safely(
                team_id,
                reserved_tokens,
                estimated_cost.total_cost_inr,
            )

        except Exception:
            logger.exception("Budget cleanup failed after usage validation.")

            raise HTTPException(
                status_code=500,
                detail="Usage validation failed and reservation cleanup failed.",
            )

        raise HTTPException(
            status_code=502,
            detail="Provider response did not contain valid usage metadata.",
        )

    try:
        prompt_tokens = usage["prompt_tokens"]
        completion_tokens = usage["completion_tokens"]

        if (
            isinstance(prompt_tokens, bool)
            or not isinstance(prompt_tokens, int)
            or isinstance(completion_tokens, bool)
            or not isinstance(completion_tokens, int)
            or prompt_tokens < 0
            or completion_tokens < 0
        ):
            raise ValueError("Invalid token usage values.")

        total_tokens = usage.get("total_tokens")

        if total_tokens is not None and total_tokens != (
            prompt_tokens + completion_tokens
        ):
            raise ValueError("Inconsistent total token count.")

    except (KeyError, TypeError, ValueError):
        try:
            release_reservation_safely(
                team_id,
                reserved_tokens,
                estimated_cost.total_cost_inr,
            )

        except Exception:
            logger.exception("Budget cleanup failed after invalid usage metadata.")

            raise HTTPException(
                status_code=500,
                detail="Invalid usage metadata and reservation cleanup failed.",
            )

        raise HTTPException(
            status_code=502,
            detail="Provider returned invalid token usage metadata.",
        )

    # Step 9: Calculate actual INR cost.
    try:
        actual_cost = calculate_cost(
            model=request.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
        )

    except PricingNotConfiguredError:
        try:
            release_reservation_safely(
                team_id,
                reserved_tokens,
                estimated_cost.total_cost_inr,
            )

        except Exception:
            logger.exception("Budget cleanup failed after pricing error.")

            raise HTTPException(
                status_code=500,
                detail="Pricing failed and reservation cleanup failed.",
            )

        raise HTTPException(
            status_code=503,
            detail="Unable to calculate actual provider cost.",
        )

    # Step 10: Atomically settle the reservation and record usage.
    try:
        settle_budget_and_record_usage(
            team_id=team_id,
            reserved_tokens=reserved_tokens,
            reserved_cost_inr=estimated_cost.total_cost_inr,
            model=request.model,
            provider=provider.provider_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            cost_inr=actual_cost.total_cost_inr,
            latency_ms=latency_ms,
            status="success",
        )

    except Exception:
        # Temporary diagnostic logging: the terminal will show the
        # underlying database or settlement exception.
        logger.exception(
            "Usage settlement failed for team_id=%s, model=%s",
            team_id,
            request.model,
        )

        raise HTTPException(
            status_code=500,
            detail="Provider succeeded, but usage settlement failed.",
        )

    return response
