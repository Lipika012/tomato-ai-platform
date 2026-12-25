
from decimal import Decimal

import pytest

from backend.app.gateway import pricing
from backend.app.gateway.pricing import (
    PricingNotConfiguredError,
    calculate_cost,
    get_model_pricing,
)


def test_rejects_unconfigured_model():
    with pytest.raises(PricingNotConfiguredError):
        get_model_pricing("unknown-model")


def test_rejects_missing_model_pricing(monkeypatch):
    monkeypatch.setattr(
        pricing.settings,
        "openai_gpt_4o_mini_input_usd_per_1m",
        None,
    )

    with pytest.raises(PricingNotConfiguredError):
        get_model_pricing("gpt-4o-mini")


def test_rejects_missing_exchange_rate(monkeypatch):
    monkeypatch.setattr(pricing.settings, "usd_to_inr", None)

    with pytest.raises(PricingNotConfiguredError):
        calculate_cost("gpt-4o-mini", 1000, 500)


def test_rejects_negative_token_counts():
    with pytest.raises(ValueError):
        calculate_cost("gpt-4o-mini", -1, 500)


def test_calculates_cost_correctly(monkeypatch):
    monkeypatch.setattr(
        pricing.settings,
        "openai_gpt_4o_mini_input_usd_per_1m",
        Decimal("1.00"),
    )
    monkeypatch.setattr(
        pricing.settings,
        "openai_gpt_4o_mini_output_usd_per_1m",
        Decimal("2.00"),
    )
    monkeypatch.setattr(
        pricing.settings,
        "usd_to_inr",
        Decimal("80"),
    )

    result = calculate_cost(
        model="gpt-4o-mini",
        prompt_tokens=1000,
        completion_tokens=500,
    )

    assert result.input_cost_usd == Decimal("0.001")
    assert result.output_cost_usd == Decimal("0.001")
    assert result.total_cost_usd == Decimal("0.002")
    assert result.total_cost_inr == Decimal("0.160000")


def test_rejects_negative_configured_pricing(monkeypatch):
    monkeypatch.setattr(
        pricing.settings,
        "openai_gpt_4o_mini_input_usd_per_1m",
        Decimal("-1"),
    )
    monkeypatch.setattr(
        pricing.settings,
        "openai_gpt_4o_mini_output_usd_per_1m",
        Decimal("2"),
    )

    with pytest.raises(PricingNotConfiguredError):
        get_model_pricing("gpt-4o-mini")

