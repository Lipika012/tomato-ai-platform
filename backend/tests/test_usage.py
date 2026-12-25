
from decimal import Decimal

import pytest

from backend.app.database.session import SessionLocal
from backend.app.database.models import Team, UsageRecord
from backend.app.gateway.auth import create_api_key, register_team
from backend.app.gateway.usage import (
    record_usage,
    settle_budget_and_record_usage,
)
from backend.app.gateway.budgets import (
    BudgetExceededError,
    reserve_budget,
)


TEST_TEAM_ID = "usage-test-team"


@pytest.fixture
def usage_test_team():
    db = SessionLocal()

    try:
        db.query(UsageRecord).filter(
            UsageRecord.team_id == TEST_TEAM_ID
        ).delete()

        old_team = db.get(Team, TEST_TEAM_ID)

        if old_team:
            db.delete(old_team)

        db.commit()
    finally:
        db.close()

    register_team(
        team_id=TEST_TEAM_ID,
        name="Usage Test Team",
        api_key=create_api_key(),
    )

    yield TEST_TEAM_ID

    db = SessionLocal()

    try:
        db.query(UsageRecord).filter(
            UsageRecord.team_id == TEST_TEAM_ID
        ).delete()

        team = db.get(Team, TEST_TEAM_ID)

        if team:
            db.delete(team)

        db.commit()
    finally:
        db.close()


def configure_team_budget(
    team_id,
    token_budget=1_000_000,
    monthly_budget=Decimal("5000.00"),
):
    db = SessionLocal()

    try:
        team = db.get(Team, team_id)
        team.token_budget = token_budget
        team.monthly_budget_inr = monthly_budget
        db.commit()
    finally:
        db.close()


def get_team(team_id):
    db = SessionLocal()
    try:
        return db.get(Team, team_id)
    finally:
        db.close()


def get_usage_records(team_id):
    db = SessionLocal()
    try:
        return (
            db.query(UsageRecord)
            .filter(UsageRecord.team_id == team_id)
            .all()
        )
    finally:
        db.close()


def test_record_usage(usage_test_team):
    record_usage(
        team_id=usage_test_team,
        model="gpt-4o-mini",
        provider="openai",
        prompt_tokens=100,
        completion_tokens=50,
        cost_inr=Decimal("0.25"),
        latency_ms=450,
    )

    team = get_team(usage_test_team)
    records = get_usage_records(usage_test_team)

    assert team.tokens_used == 150
    assert team.monthly_spend_inr == Decimal("0.25")
    assert len(records) == 1
    assert records[0].total_tokens == 150


def test_record_multiple_usage_requests(usage_test_team):
    record_usage(
        team_id=usage_test_team,
        model="gpt-4o-mini",
        provider="openai",
        prompt_tokens=100,
        completion_tokens=50,
        cost_inr=Decimal("0.25"),
        latency_ms=450,
    )

    record_usage(
        team_id=usage_test_team,
        model="gemini-2.5-flash",
        provider="gemini",
        prompt_tokens=200,
        completion_tokens=100,
        cost_inr=Decimal("0.40"),
        latency_ms=600,
    )

    team = get_team(usage_test_team)
    records = get_usage_records(usage_test_team)

    assert team.tokens_used == 450
    assert team.monthly_spend_inr == Decimal("0.65")
    assert len(records) == 2


def test_record_usage_rejects_token_budget_exceeded(usage_test_team):
    configure_team_budget(
        usage_test_team,
        token_budget=100,
    )

    with pytest.raises(BudgetExceededError):
        record_usage(
            team_id=usage_test_team,
            model="gpt-4o-mini",
            provider="openai",
            prompt_tokens=70,
            completion_tokens=31,
            cost_inr=Decimal("0.25"),
            latency_ms=450,
        )

    team = get_team(usage_test_team)

    assert team.tokens_used == 0
    assert len(get_usage_records(usage_test_team)) == 0


def test_record_usage_rejects_spending_budget_exceeded(usage_test_team):
    configure_team_budget(
        usage_test_team,
        monthly_budget=Decimal("1.00"),
    )

    with pytest.raises(BudgetExceededError):
        record_usage(
            team_id=usage_test_team,
            model="gpt-4o-mini",
            provider="openai",
            prompt_tokens=50,
            completion_tokens=50,
            cost_inr=Decimal("1.01"),
            latency_ms=450,
        )

    team = get_team(usage_test_team)

    assert team.tokens_used == 0
    assert team.monthly_spend_inr == Decimal("0.00")
    assert len(get_usage_records(usage_test_team)) == 0


def test_settle_budget_and_record_usage(usage_test_team):
    reserve_budget(
        team_id=usage_test_team,
        estimated_tokens=200,
        estimated_cost_inr=Decimal("0.50"),
    )

    settle_budget_and_record_usage(
        team_id=usage_test_team,
        reserved_tokens=200,
        reserved_cost_inr=Decimal("0.50"),
        model="gpt-4o-mini",
        provider="openai",
        prompt_tokens=100,
        completion_tokens=50,
        cost_inr=Decimal("0.25"),
        latency_ms=450,
    )

    team = get_team(usage_test_team)
    records = get_usage_records(usage_test_team)

    assert team.tokens_reserved == 0
    assert team.spend_reserved_inr == Decimal("0.00")
    assert team.tokens_used == 150
    assert team.monthly_spend_inr == Decimal("0.25")
    assert len(records) == 1


def test_settlement_failure_does_not_change_team(usage_test_team):
    reserve_budget(
        team_id=usage_test_team,
        estimated_tokens=200,
        estimated_cost_inr=Decimal("0.50"),
    )

    with pytest.raises(ValueError):
        settle_budget_and_record_usage(
            team_id=usage_test_team,
            reserved_tokens=300,
            reserved_cost_inr=Decimal("0.50"),
            model="gpt-4o-mini",
            provider="openai",
            prompt_tokens=100,
            completion_tokens=50,
            cost_inr=Decimal("0.25"),
            latency_ms=450,
        )

    team = get_team(usage_test_team)

    assert team.tokens_reserved == 200
    assert team.tokens_used == 0
    assert team.monthly_spend_inr == Decimal("0.00")
    assert len(get_usage_records(usage_test_team)) == 0


def test_settlement_rejects_actual_tokens_exceeding_budget(usage_test_team):
    configure_team_budget(
        usage_test_team,
        token_budget=100,
    )

    reserve_budget(
        team_id=usage_test_team,
        estimated_tokens=80,
        estimated_cost_inr=Decimal("1.00"),
    )

    with pytest.raises(BudgetExceededError, match="Actual usage"):
        settle_budget_and_record_usage(
            team_id=usage_test_team,
            reserved_tokens=80,
            reserved_cost_inr=Decimal("1.00"),
            model="gpt-4o-mini",
            provider="openai",
            prompt_tokens=70,
            completion_tokens=31,
            cost_inr=Decimal("0.50"),
            latency_ms=450,
        )

    team = get_team(usage_test_team)

    assert team.tokens_used == 0
    assert team.tokens_reserved == 80
    assert team.monthly_spend_inr == Decimal("0.00")
    assert team.spend_reserved_inr == Decimal("1.00")
    assert len(get_usage_records(usage_test_team)) == 0


def test_settlement_rejects_actual_cost_exceeding_budget(usage_test_team):
    configure_team_budget(
        usage_test_team,
        monthly_budget=Decimal("1.00"),
    )

    reserve_budget(
        team_id=usage_test_team,
        estimated_tokens=200,
        estimated_cost_inr=Decimal("0.90"),
    )

    with pytest.raises(BudgetExceededError, match="Actual usage"):
        settle_budget_and_record_usage(
            team_id=usage_test_team,
            reserved_tokens=200,
            reserved_cost_inr=Decimal("0.90"),
            model="gpt-4o-mini",
            provider="openai",
            prompt_tokens=50,
            completion_tokens=50,
            cost_inr=Decimal("1.01"),
            latency_ms=450,
        )

    team = get_team(usage_test_team)

    assert team.tokens_used == 0
    assert team.tokens_reserved == 200
    assert team.monthly_spend_inr == Decimal("0.00")
    assert team.spend_reserved_inr == Decimal("0.90")
    assert len(get_usage_records(usage_test_team)) == 0
