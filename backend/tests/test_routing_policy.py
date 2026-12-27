
from decimal import Decimal

from backend.app.gateway.routing import (
    ModelRoute,
    RoutingError,
    RoutingService,
)


def make_routes():
    return [
        ModelRoute(
            model="gpt-4o-mini",
            provider="openai",
            input_cost_per_million=Decimal("0.15"),
            output_cost_per_million=Decimal("0.60"),
            estimated_latency_ms=500,
            quality_score=0.90,
        ),
        ModelRoute(
            model="gemini-2.5-flash",
            provider="gemini",
            input_cost_per_million=Decimal("0.10"),
            output_cost_per_million=Decimal("0.40"),
            estimated_latency_ms=300,
            quality_score=0.85,
        ),
    ]


def test_cheapest_strategy():
    service = RoutingService(make_routes())

    route = service.select_route("cheapest")

    assert route.model == "gemini-2.5-flash"


def test_fastest_strategy():
    service = RoutingService(make_routes())

    route = service.select_route("fastest")

    assert route.model == "gemini-2.5-flash"


def test_quality_strategy():
    service = RoutingService(make_routes())

    route = service.select_route("quality")

    assert route.model == "gpt-4o-mini"


def test_invalid_strategy():
    service = RoutingService(make_routes())

    try:
        service.select_route("random")
        assert False, "Expected RoutingError"
    except RoutingError:
        pass


def test_empty_routes():
    service = RoutingService([])

    try:
        service.select_route("cheapest")
        assert False, "Expected RoutingError"
    except RoutingError:
        pass

def test_resolves_configured_openai_fallback(monkeypatch):
    from backend.app.gateway import routing

    monkeypatch.setattr(
        routing.settings,
        "fallback_gpt_4o_mini",
        "gemini-2.5-flash",
    )

    service = RoutingService()

    assert service.get_fallback_model("gpt-4o-mini") == "gemini-2.5-flash"


def test_resolves_configured_gemini_fallback(monkeypatch):
    from backend.app.gateway import routing

    monkeypatch.setattr(
        routing.settings,
        "fallback_gemini_2_5_flash",
        "gpt-4o-mini",
    )

    service = RoutingService()

    assert service.get_fallback_model("gemini-2.5-flash") == "gpt-4o-mini"


def test_returns_none_when_fallback_is_not_configured(monkeypatch):
    from backend.app.gateway import routing

    monkeypatch.setattr(routing.settings, "fallback_gpt_4o_mini", "")

    service = RoutingService()

    assert service.get_fallback_model("gpt-4o-mini") is None


def test_rejects_unsupported_fallback_model(monkeypatch):
    from backend.app.gateway import routing

    monkeypatch.setattr(
        routing.settings,
        "fallback_gpt_4o_mini",
        "unknown-model",
    )

    service = RoutingService()

    assert service.get_fallback_model("gpt-4o-mini") is None