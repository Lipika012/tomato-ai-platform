
from decimal import Decimal

import pytest

from backend.app.database.session import SessionLocal
from backend.app.database.models import Team
from backend.app.gateway.auth import create_api_key, register_team
from backend.app.gateway.budgets import (
    BudgetExceededError,
    check_team_budget,
    reserve_budget,
    release_budget,
    settle_budget,
)


@pytest.fixture
def budget_team():
    team_id = "test-budget-team"
    api_key = create_api_key()

    db = SessionLocal()
    try:
        db.query(Team).filter(Team.team_id == team_id).delete()
        db.commit()
    finally:
        db.close()

    register_team(team_id, "Budget Test Team", api_key)

    db = SessionLocal()
    try:
        team = db.get(Team, team_id)
        team.token_budget = 1000
        team.tokens_used = 200
        team.tokens_reserved = 0
        team.monthly_budget_inr = Decimal("100.00")
        team.monthly_spend_inr = Decimal("25.00")
        team.spend_reserved_inr = Decimal("0.00")
        db.commit()
    finally:
        db.close()

    yield team_id

    db = SessionLocal()
    try:
        db.query(Team).filter(Team.team_id == team_id).delete()
        db.commit()
    finally:
        db.close()


def get_team(team_id):
    db = SessionLocal()
    try:
        return db.get(Team, team_id)
    finally:
        db.close()


def test_allows_request_within_budget(budget_team):
    check_team_budget(
        budget_team,
        estimated_tokens=100,
        estimated_cost_inr=Decimal("10.00"),
    )


def test_rejects_request_exceeding_token_budget(budget_team):
    with pytest.raises(BudgetExceededError, match="token budget"):
        check_team_budget(
            budget_team,
            estimated_tokens=801,
            estimated_cost_inr=Decimal("1.00"),
        )


def test_rejects_request_exceeding_spending_budget(budget_team):
    with pytest.raises(BudgetExceededError, match="spending budget"):
        check_team_budget(
            budget_team,
            estimated_tokens=100,
            estimated_cost_inr=Decimal("80.00"),
        )


def test_rejects_unknown_team():
    with pytest.raises(ValueError, match="Team not found"):
        check_team_budget("nonexistent-budget-team")


def test_reserves_budget(budget_team):
    reserve_budget(
        budget_team,
        estimated_tokens=300,
        estimated_cost_inr=Decimal("20.00"),
    )

    team = get_team(budget_team)

    assert team.tokens_reserved == 300
    assert team.spend_reserved_inr == Decimal("20.00")


def test_reservation_reduces_available_budget(budget_team):
    reserve_budget(
        budget_team,
        estimated_tokens=700,
        estimated_cost_inr=Decimal("50.00"),
    )

    with pytest.raises(BudgetExceededError):
        reserve_budget(
            budget_team,
            estimated_tokens=101,
            estimated_cost_inr=Decimal("1.00"),
        )


def test_releases_reservation(budget_team):
    reserve_budget(
        budget_team,
        estimated_tokens=300,
        estimated_cost_inr=Decimal("20.00"),
    )

    release_budget(
        budget_team,
        reserved_tokens=300,
        reserved_cost_inr=Decimal("20.00"),
    )

    team = get_team(budget_team)

    assert team.tokens_reserved == 0
    assert team.spend_reserved_inr == Decimal("0.00")
    assert team.tokens_used == 200


def test_settles_reservation_with_actual_usage(budget_team):
    reserve_budget(
        budget_team,
        estimated_tokens=300,
        estimated_cost_inr=Decimal("20.00"),
    )

    settle_budget(
        budget_team,
        reserved_tokens=300,
        reserved_cost_inr=Decimal("20.00"),
        actual_tokens=250,
        actual_cost_inr=Decimal("15.00"),
    )

    team = get_team(budget_team)

    assert team.tokens_reserved == 0
    assert team.spend_reserved_inr == Decimal("0.00")
    assert team.tokens_used == 450
    assert team.monthly_spend_inr == Decimal("40.00")


def test_rejects_settlement_exceeding_token_budget(budget_team):
    reserve_budget(
        budget_team,
        estimated_tokens=700,
        estimated_cost_inr=Decimal("10.00"),
    )

    with pytest.raises(BudgetExceededError, match="Actual usage"):
        settle_budget(
            budget_team,
            reserved_tokens=700,
            reserved_cost_inr=Decimal("10.00"),
            actual_tokens=801,
            actual_cost_inr=Decimal("1.00"),
        )

    team = get_team(budget_team)

    # Failed settlement must preserve the reservation and usage.
    assert team.tokens_used == 200
    assert team.tokens_reserved == 700
    assert team.monthly_spend_inr == Decimal("25.00")
    assert team.spend_reserved_inr == Decimal("10.00")


def test_rejects_settlement_exceeding_spending_budget(budget_team):
    reserve_budget(
        budget_team,
        estimated_tokens=100,
        estimated_cost_inr=Decimal("75.00"),
    )

    with pytest.raises(BudgetExceededError, match="Actual usage"):
        settle_budget(
            budget_team,
            reserved_tokens=100,
            reserved_cost_inr=Decimal("75.00"),
            actual_tokens=50,
            actual_cost_inr=Decimal("76.00"),
        )

    team = get_team(budget_team)

    assert team.tokens_used == 200
    assert team.tokens_reserved == 100
    assert team.monthly_spend_inr == Decimal("25.00")
    assert team.spend_reserved_inr == Decimal("75.00")


def test_rejects_negative_reservation(budget_team):
    with pytest.raises(ValueError, match="negative"):
        reserve_budget(
            budget_team,
            estimated_tokens=-10,
            estimated_cost_inr=Decimal("1.00"),
        )


def test_rejects_releasing_same_reservation_twice(budget_team):
    reserve_budget(
        budget_team,
        estimated_tokens=100,
        estimated_cost_inr=Decimal("5.00"),
    )

    release_budget(
        budget_team,
        reserved_tokens=100,
        reserved_cost_inr=Decimal("5.00"),
    )

    with pytest.raises(ValueError, match="Reservation not found"):
        release_budget(
            budget_team,
            reserved_tokens=100,
            reserved_cost_inr=Decimal("5.00"),
        )
