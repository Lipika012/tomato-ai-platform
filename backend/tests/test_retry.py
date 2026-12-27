import httpx
import openai
import pytest

from google.genai import errors as gemini_errors

from backend.app.gateway.retry import (
    calculate_retry_delay,
    is_retryable_provider_error,
)


def make_openai_response(status_code: int):
    return httpx.Response(
        status_code,
        request=httpx.Request(
            "POST",
            "https://api.openai.com/v1/chat/completions",
        ),
    )


@pytest.mark.parametrize(
    "error",
    [
        openai.APIConnectionError(
            request=httpx.Request(
                "POST",
                "https://api.openai.com/v1/chat/completions",
            )
        ),
        openai.APITimeoutError(
            request=httpx.Request(
                "POST",
                "https://api.openai.com/v1/chat/completions",
            )
        ),
        openai.RateLimitError(
            "rate limited",
            response=make_openai_response(429),
            body=None,
        ),
        openai.InternalServerError(
            "server error",
            response=make_openai_response(500),
            body=None,
        ),
    ],
)
def test_openai_transient_errors_are_retryable(error):
    assert is_retryable_provider_error(error) is True


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 422],
)
def test_openai_client_errors_are_not_retryable(status_code):
    error = openai.BadRequestError(
        "invalid request",
        response=make_openai_response(status_code),
        body=None,
    )

    assert is_retryable_provider_error(error) is False


@pytest.mark.parametrize(
    "status_code",
    [429, 500, 502, 503, 504],
)
def test_gemini_transient_status_codes_are_retryable(status_code):
    error = gemini_errors.APIError(
        code=status_code,
        response_json={"error": {"message": "temporary failure"}},
    )

    assert is_retryable_provider_error(error) is True


@pytest.mark.parametrize(
    "status_code",
    [400, 401, 403, 404, 422],
)
def test_gemini_client_status_codes_are_not_retryable(status_code):
    error = gemini_errors.APIError(
        code=status_code,
        response_json={"error": {"message": "client failure"}},
    )

    assert is_retryable_provider_error(error) is False


def test_unrelated_errors_are_not_retryable():
    assert is_retryable_provider_error(RuntimeError("missing API key")) is False
    assert is_retryable_provider_error(ValueError("invalid input")) is False


def test_retry_delay_is_bounded_and_increases():
    first = calculate_retry_delay(0)
    second = calculate_retry_delay(1)

    assert 0.5 <= first <= 0.625
    assert 1.0 <= second <= 1.25

import asyncio

from backend.app.gateway.retry import retry_async


def test_retry_async_succeeds_after_transient_failure(monkeypatch):
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1

        if calls < 3:
            raise openai.APITimeoutError(
                request=httpx.Request(
                    "POST",
                    "https://api.openai.com/v1/chat/completions",
                )
            )

        return "success"

    async def no_sleep(delay):
        pass

    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    result = asyncio.run(retry_async(operation, max_retries=2))

    assert result == "success"
    assert calls == 3


def test_retry_async_stops_after_max_retries(monkeypatch):
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1

        raise openai.APITimeoutError(
            request=httpx.Request(
                "POST",
                "https://api.openai.com/v1/chat/completions",
            )
        )

    async def no_sleep(delay):
        pass

    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    with pytest.raises(openai.APITimeoutError):
        asyncio.run(retry_async(operation, max_retries=2))

    assert calls == 3


def test_retry_async_does_not_retry_authentication_error(monkeypatch):
    calls = 0

    async def operation():
        nonlocal calls
        calls += 1

        raise openai.AuthenticationError(
            "unauthorized",
            response=make_openai_response(401),
            body=None,
        )

    async def no_sleep(delay):
        pass

    monkeypatch.setattr(asyncio, "sleep", no_sleep)

    with pytest.raises(openai.AuthenticationError):
        asyncio.run(retry_async(operation, max_retries=2))

    assert calls == 1