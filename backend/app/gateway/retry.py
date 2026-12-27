import asyncio
import random

import openai
from google.genai import errors as gemini_errors


MAX_RETRIES = 2
BASE_DELAY_SECONDS = 0.5
MAX_DELAY_SECONDS = 4.0

RETRYABLE_GEMINI_STATUS_CODES = {
    429,
    500,
    502,
    503,
    504,
}


def is_retryable_provider_error(error: Exception) -> bool:
    """Identify transient errors that are safe to retry."""

    # OpenAI transient errors
    if isinstance(
        error,
        (
            openai.APIConnectionError,
            openai.APITimeoutError,
            openai.RateLimitError,
            openai.InternalServerError,
        ),
    ):
        return True

    # Gemini transient server errors
    if isinstance(error, gemini_errors.ServerError):
        return True

    # Gemini API errors: inspect HTTP status.
    if isinstance(error, gemini_errors.APIError):
        return getattr(error, "code", None) in RETRYABLE_GEMINI_STATUS_CODES

    return False


def calculate_retry_delay(attempt: int) -> float:
    """Calculate bounded exponential backoff with jitter."""

    delay = min(
        BASE_DELAY_SECONDS * (2 ** attempt),
        MAX_DELAY_SECONDS,
    )

    return delay + random.uniform(0, delay * 0.25)


async def retry_async(operation, max_retries: int = MAX_RETRIES):
    """Execute an async operation with bounded transient-error retries."""

    if max_retries < 0:
        raise ValueError("max_retries cannot be negative.")

    for attempt in range(max_retries + 1):
        try:
            return await operation()

        except Exception as error:
            if (
                attempt >= max_retries
                or not is_retryable_provider_error(error)
            ):
                raise

            await asyncio.sleep(calculate_retry_delay(attempt))