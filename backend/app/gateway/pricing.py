
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from backend.app.config import settings


MILLION = Decimal("1000000")
COST_PRECISION = Decimal("0.000001")


class PricingNotConfiguredError(Exception):
    """Raised when model pricing or currency conversion is unavailable."""


@dataclass(frozen=True)
class ModelPricing:
    input_usd_per_1m: Decimal
    output_usd_per_1m: Decimal


@dataclass(frozen=True)
class CostBreakdown:
    input_cost_usd: Decimal
    output_cost_usd: Decimal
    total_cost_usd: Decimal
    total_cost_inr: Decimal


def get_model_pricing(model: str) -> ModelPricing:
    """Return configured pricing for a supported model."""

    pricing_map = {
        "gpt-4o-mini": (
            settings.openai_gpt_4o_mini_input_usd_per_1m,
            settings.openai_gpt_4o_mini_output_usd_per_1m,
        ),
        "gemini-2.5-flash": (
            settings.gemini_2_5_flash_input_usd_per_1m,
            settings.gemini_2_5_flash_output_usd_per_1m,
        ),
    }

    prices = pricing_map.get(model)

    if prices is None:
        raise PricingNotConfiguredError(
            f"Pricing is not configured for model: {model}"
        )

    input_price, output_price = prices

    if input_price is None or output_price is None:
        raise PricingNotConfiguredError(
            f"Input or output pricing is missing for model: {model}"
        )

    if input_price < 0 or output_price < 0:
        raise PricingNotConfiguredError(
            f"Invalid negative pricing configured for model: {model}"
        )

    return ModelPricing(
        input_usd_per_1m=input_price,
        output_usd_per_1m=output_price,
    )


def calculate_cost(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> CostBreakdown:
    """Calculate model usage cost in USD and INR."""

    if prompt_tokens < 0 or completion_tokens < 0:
        raise ValueError("Token counts cannot be negative.")

    if settings.usd_to_inr is None:
        raise PricingNotConfiguredError(
            "USD_TO_INR is not configured."
        )

    if settings.usd_to_inr <= 0:
        raise PricingNotConfiguredError(
            "USD_TO_INR must be greater than zero."
        )

    pricing = get_model_pricing(model)

    input_cost = (
        Decimal(prompt_tokens) * pricing.input_usd_per_1m / MILLION
    )

    output_cost = (
        Decimal(completion_tokens) * pricing.output_usd_per_1m / MILLION
    )

    total_usd = input_cost + output_cost
    total_inr = total_usd * settings.usd_to_inr

    return CostBreakdown(
        input_cost_usd=input_cost,
        output_cost_usd=output_cost,
        total_cost_usd=total_usd,
        total_cost_inr=total_inr.quantize(
            COST_PRECISION,
            rounding=ROUND_HALF_UP,
        ),
    )
