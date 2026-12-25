
from redis import Redis

from backend.app.config import settings


redis_client = Redis.from_url(
    settings.redis_url,
    decode_responses=True,
    socket_connect_timeout=3,
)


RATE_LIMIT_SCRIPT = """
local current = redis.call("INCR", KEYS[1])

if current == 1 then
    redis.call("EXPIRE", KEYS[1], ARGV[1])
end

local ttl = redis.call("TTL", KEYS[1])

return {current, ttl}
"""


rate_limit_script = redis_client.register_script(RATE_LIMIT_SCRIPT)


class RateLimitExceededError(Exception):
    def __init__(self, limit: int, retry_after: int):
        self.limit = limit
        self.retry_after = retry_after
        super().__init__("Requests per minute limit exceeded.")


def check_rate_limit(team_id: str, requests_per_minute: int):
    """
    Allow requests up to the team's configured per-minute limit.
    Uses an atomic Redis counter with a fixed 60-second window.
    """

    if requests_per_minute <= 0:
        raise ValueError("Requests per minute must be greater than zero.")

    key = f"rate_limit:{team_id}"

    try:
        result = rate_limit_script(
            keys=[key],
            args=[60],
        )

        request_count = int(result[0])
        ttl = max(int(result[1]), 1)

    except Exception as error:
        raise RuntimeError("Rate limiting service unavailable.") from error

    if request_count > requests_per_minute:
        raise RateLimitExceededError(
            limit=requests_per_minute,
            retry_after=ttl,
        )

    return {
        "allowed": True,
        "remaining": requests_per_minute - request_count,
        "retry_after": ttl,
    }
