"""Fixed-window rate limiting in Redis (ADR 0015), for credential endpoints.

Rates use the `<count>/<period>` format (`10/minute`); counters are keyed by scope, client IP, and
window, so every API process shares them. Exceeding the budget answers 429 `error.throttled`.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Request, status
from redis import Redis

from bemfarma.platform.http import codes
from bemfarma.platform.http.constants import (
    RATE_LIMIT_KEY_PREFIX,
    RATE_PERIOD_SECONDS,
    RETRY_AFTER_HEADER,
    UNKNOWN_CLIENT,
)
from bemfarma.platform.http.exceptions import HttpError

logger = logging.getLogger(__name__)


class InvalidRateError(ValueError):
    def __init__(self, raw_rate: str) -> None:
        periods = ', '.join(RATE_PERIOD_SECONDS)
        super().__init__(f'Rate {raw_rate!r} must look like "<count>/<period>" with a period in: {periods}.')


@dataclass(frozen=True, slots=True)
class Rate:
    requests: int
    period_seconds: int


def parse_rate(raw_rate: str) -> Rate:
    """`10/minute` → 10 requests per 60 seconds; the period's first letter is enough (`10/m`)."""
    count, separator, period = raw_rate.strip().partition('/')
    seconds = RATE_PERIOD_SECONDS.get(period.strip()[:1].lower()) if separator else None
    if seconds is None or not count.strip().isdigit() or int(count) <= 0:
        raise InvalidRateError(raw_rate)
    return Rate(requests=int(count), period_seconds=seconds)


@dataclass(frozen=True, slots=True)
class RateLimits:
    """Rates per scope and the Redis client that counts requests, set on `app.state`."""

    redis: Redis
    rates: dict[str, Rate]


def get_rate_limits(request: Request) -> RateLimits:
    rate_limits = request.app.state.rate_limits
    if not isinstance(rate_limits, RateLimits):
        raise RuntimeError('The application has no rate limits; build it with config.app.create_app().')
    return rate_limits


def rate_limited(scope: str) -> Callable[[Request], None]:
    """Dependency that counts one request against `scope` and rejects it beyond the budget."""

    def check(request: Request) -> None:
        rate_limits = get_rate_limits(request)
        rate = rate_limits.rates[scope]
        client = request.client.host if request.client else UNKNOWN_CLIENT
        window = int(time.time()) // rate.period_seconds
        key = f'{RATE_LIMIT_KEY_PREFIX}:{scope}:{client}:{window}'
        pipeline = rate_limits.redis.pipeline()
        pipeline.incr(key)
        pipeline.expire(key, rate.period_seconds, nx=True)
        count = int(pipeline.execute()[0])
        if count > rate.requests:
            retry_after = rate.period_seconds - int(time.time()) % rate.period_seconds
            logger.warning('http.rate_limited', extra={'scope': scope})
            raise HttpError(
                status.HTTP_429_TOO_MANY_REQUESTS,
                codes.THROTTLED,
                headers={RETRY_AFTER_HEADER: str(retry_after)},
            )

    return check
