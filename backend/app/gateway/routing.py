
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from backend.app.config import settings
from backend.app.providers.registry import provider_registry


RoutingStrategy = Literal["cheapest", "fastest", "quality"]


@dataclass(frozen=True)
class ModelRoute:
    model: str
    provider: str
    input_cost_per_million: Decimal
    output_cost_per_million: Decimal
    estimated_latency_ms: int
    quality_score: float


class RoutingError(Exception):
    pass


class RoutingService:
    """Select models and resolve explicitly configured fallbacks."""

    def __init__(self, routes: list[ModelRoute] | None = None):
        self.routes = routes if routes is not None else [
            ModelRoute(
                model="gpt-4o-mini",
                provider="openai",
                input_cost_per_million=Decimal("0"),
                output_cost_per_million=Decimal("0"),
                estimated_latency_ms=500,
                quality_score=0.90,
            ),
            ModelRoute(
                model="gemini-2.5-flash",
                provider="gemini",
                input_cost_per_million=Decimal("0"),
                output_cost_per_million=Decimal("0"),
                estimated_latency_ms=450,
                quality_score=0.88,
            ),
        ]

    def select_route(self, strategy: RoutingStrategy) -> ModelRoute:
        if strategy not in ("cheapest", "fastest", "quality"):
            raise RoutingError("Unsupported routing strategy.")

        if not self.routes:
            raise RoutingError("No routing candidates configured.")

        if strategy == "cheapest":
            return min(
                self.routes,
                key=lambda route: (
                    route.input_cost_per_million
                    + route.output_cost_per_million
                ),
            )

        if strategy == "fastest":
            return min(
                self.routes,
                key=lambda route: route.estimated_latency_ms,
            )

        return max(self.routes, key=lambda route: route.quality_score)

    def get_provider(self, model: str):
        try:
            return provider_registry.get_provider(model)
        except ValueError as error:
            raise RoutingError(str(error)) from error

    def get_fallback_model(self, model: str) -> str | None:
        """Return the explicitly configured fallback for a model."""

        fallback_map = {
            "gpt-4o-mini": settings.fallback_gpt_4o_mini,
            "gemini-2.5-flash": settings.fallback_gemini_2_5_flash,
        }

        fallback = fallback_map.get(model, "").strip()

        if not fallback or fallback == model:
            return None

        try:
            self.get_provider(fallback)
        except RoutingError:
            return None

        return fallback


routing_service = RoutingService()
