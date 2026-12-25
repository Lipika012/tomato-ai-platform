
from decimal import Decimal

from sqlalchemy import select, update

from backend.app.database.session import SessionLocal
from backend.app.database.models import Team


class BudgetExceededError(Exception):
    pass


def check_team_budget(
    team_id: str,
    estimated_tokens: int = 0,
    estimated_cost_inr: Decimal = Decimal("0.00"),
):
    """Check available budget without reserving it."""

    if estimated_tokens < 0 or estimated_cost_inr < 0:
        raise ValueError("Estimated usage cannot be negative.")

    db = SessionLocal()

    try:
        team = db.execute(
            select(Team).where(Team.team_id == team_id)
        ).scalar_one_or_none()

        if not team:
            raise ValueError("Team not found.")

        if (
            team.tokens_used
            + team.tokens_reserved
            + estimated_tokens
            > team.token_budget
        ):
            raise BudgetExceededError("Team token budget exceeded.")

        if (
            team.monthly_spend_inr
            + team.spend_reserved_inr
            + estimated_cost_inr
            > team.monthly_budget_inr
        ):
            raise BudgetExceededError(
                "Team monthly spending budget exceeded."
            )

    finally:
        db.close()


def reserve_budget(
    team_id: str,
    estimated_tokens: int,
    estimated_cost_inr: Decimal,
):
    """Atomically reserve token and spending budget."""

    if estimated_tokens < 0 or estimated_cost_inr < 0:
        raise ValueError("Reservation amounts cannot be negative.")

    db = SessionLocal()

    try:
        result = db.execute(
            update(Team)
            .where(
                Team.team_id == team_id,
                Team.tokens_used
                + Team.tokens_reserved
                + estimated_tokens <= Team.token_budget,
                Team.monthly_spend_inr
                + Team.spend_reserved_inr
                + estimated_cost_inr <= Team.monthly_budget_inr,
            )
            .values(
                tokens_reserved=Team.tokens_reserved + estimated_tokens,
                spend_reserved_inr=(
                    Team.spend_reserved_inr + estimated_cost_inr
                ),
            )
            .returning(Team.team_id)
        )

        reserved_team = result.scalar_one_or_none()

        if reserved_team is None:
            team_exists = db.execute(
                select(Team.team_id).where(Team.team_id == team_id)
            ).scalar_one_or_none()

            if team_exists is None:
                raise ValueError("Team not found.")

            raise BudgetExceededError("Team budget exceeded.")

        db.commit()
        return True

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def release_budget(
    team_id: str,
    reserved_tokens: int,
    reserved_cost_inr: Decimal,
):
    """Release reserved amounts when a provider request fails."""

    if reserved_tokens < 0 or reserved_cost_inr < 0:
        raise ValueError("Reservation amounts cannot be negative.")

    db = SessionLocal()

    try:
        result = db.execute(
            update(Team)
            .where(
                Team.team_id == team_id,
                Team.tokens_reserved >= reserved_tokens,
                Team.spend_reserved_inr >= reserved_cost_inr,
            )
            .values(
                tokens_reserved=Team.tokens_reserved - reserved_tokens,
                spend_reserved_inr=(
                    Team.spend_reserved_inr - reserved_cost_inr
                ),
            )
        )

        if result.rowcount == 0:
            raise ValueError("Reservation not found or already released.")

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def settle_budget(
    team_id: str,
    reserved_tokens: int,
    reserved_cost_inr: Decimal,
    actual_tokens: int,
    actual_cost_inr: Decimal,
):
    """
    Release the reservation and record actual usage.

    The database update also checks that actual usage fits within
    the team's budget after this reservation is released.
    """

    if (
        reserved_tokens < 0
        or reserved_cost_inr < 0
        or actual_tokens < 0
        or actual_cost_inr < 0
    ):
        raise ValueError("Token and cost amounts cannot be negative.")

    db = SessionLocal()

    try:
        result = db.execute(
            update(Team)
            .where(
                Team.team_id == team_id,
                Team.tokens_reserved >= reserved_tokens,
                Team.spend_reserved_inr >= reserved_cost_inr,

                # Check the budget after releasing this reservation.
                Team.tokens_used
                + Team.tokens_reserved
                - reserved_tokens
                + actual_tokens
                <= Team.token_budget,

                Team.monthly_spend_inr
                + Team.spend_reserved_inr
                - reserved_cost_inr
                + actual_cost_inr
                <= Team.monthly_budget_inr,
            )
            .values(
                tokens_reserved=Team.tokens_reserved - reserved_tokens,
                spend_reserved_inr=(
                    Team.spend_reserved_inr - reserved_cost_inr
                ),
                tokens_used=Team.tokens_used + actual_tokens,
                monthly_spend_inr=(
                    Team.monthly_spend_inr + actual_cost_inr
                ),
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
                    "Reservation not found or already settled."
                )

            raise BudgetExceededError(
                "Actual usage would exceed the team's budget."
            )

        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()
