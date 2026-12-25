
from decimal import Decimal

from sqlalchemy import select, update

from backend.app.database.session import SessionLocal
from backend.app.database.models import Team, UsageRecord
from backend.app.gateway.budgets import BudgetExceededError


def record_usage(
    team_id: str,
    model: str,
    provider: str,
    prompt_tokens: int,
    completion_tokens: int,
    cost_inr: Decimal,
    latency_ms: int,
    status: str = "success",
):
    """Record usage only when it fits within the team's budget."""

    values_to_validate = [
        prompt_tokens,
        completion_tokens,
        cost_inr,
        latency_ms,
    ]

    if any(value < 0 for value in values_to_validate):
        raise ValueError("Usage values cannot be negative.")

    total_tokens = prompt_tokens + completion_tokens
    db = SessionLocal()

    try:
        result = db.execute(
            update(Team)
            .where(
                Team.team_id == team_id,
                Team.tokens_used + total_tokens <= Team.token_budget,
                Team.monthly_spend_inr + cost_inr
                <= Team.monthly_budget_inr,
            )
            .values(
                tokens_used=Team.tokens_used + total_tokens,
                monthly_spend_inr=Team.monthly_spend_inr + cost_inr,
            )
        )

        if result.rowcount == 0:
            team_exists = db.execute(
                select(Team.team_id).where(Team.team_id == team_id)
            ).scalar_one_or_none()

            if team_exists is None:
                raise ValueError("Team not found.")

            raise BudgetExceededError(
                "Usage would exceed the team's budget."
            )

        usage = UsageRecord(
            team_id=team_id,
            model=model,
            provider=provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_inr=cost_inr,
            latency_ms=latency_ms,
            status=status,
        )

        db.add(usage)
        db.flush()

        usage_id = usage.id
        db.commit()

        return usage_id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def settle_budget_and_record_usage(
    team_id: str,
    reserved_tokens: int,
    reserved_cost_inr: Decimal,
    model: str,
    provider: str,
    prompt_tokens: int,
    completion_tokens: int,
    cost_inr: Decimal,
    latency_ms: int,
    status: str = "success",
):
    """
    Atomically release the reservation, settle actual usage,
    enforce budget limits, and create a usage record.
    """

    values_to_validate = [
        reserved_tokens,
        reserved_cost_inr,
        prompt_tokens,
        completion_tokens,
        cost_inr,
        latency_ms,
    ]

    if any(value < 0 for value in values_to_validate):
        raise ValueError("Usage and reservation values cannot be negative.")

    total_tokens = prompt_tokens + completion_tokens
    db = SessionLocal()

    try:
        result = db.execute(
            update(Team)
            .where(
                Team.team_id == team_id,
                Team.tokens_reserved >= reserved_tokens,
                Team.spend_reserved_inr >= reserved_cost_inr,

                # Preserve other outstanding reservations.
                # Check actual usage against the remaining budget.
                Team.tokens_used
                + Team.tokens_reserved
                - reserved_tokens
                + total_tokens
                <= Team.token_budget,

                Team.monthly_spend_inr
                + Team.spend_reserved_inr
                - reserved_cost_inr
                + cost_inr
                <= Team.monthly_budget_inr,
            )
            .values(
                tokens_reserved=Team.tokens_reserved - reserved_tokens,
                spend_reserved_inr=(
                    Team.spend_reserved_inr - reserved_cost_inr
                ),
                tokens_used=Team.tokens_used + total_tokens,
                monthly_spend_inr=Team.monthly_spend_inr + cost_inr,
            )
        )

        if result.rowcount == 0:
            team = db.execute(
                select(Team).where(Team.team_id == team_id)
            ).scalar_one_or_none()

            if (
                team is None
                or team.tokens_reserved < reserved_tokens
                or team.spend_reserved_inr < reserved_cost_inr
            ):
                raise ValueError(
                    "Team not found or budget reservation could not be settled."
                )

            raise BudgetExceededError(
                "Actual usage would exceed the team's budget."
            )

        usage = UsageRecord(
            team_id=team_id,
            model=model,
            provider=provider,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
            cost_inr=cost_inr,
            latency_ms=latency_ms,
            status=status,
        )

        db.add(usage)
        db.flush()

        usage_id = usage.id
        db.commit()

        return usage_id

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
