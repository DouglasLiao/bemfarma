"""Fixed-window rate limiting in Redis (ADR 0015), for credential endpoints.

Rates use the `<count>/<period>` format (`10/minute`); counters are keyed by scope, client IP, and
window, so every API process shares them. Exceeding the budget answers 429 `error.throttled`.
`enforce_rate_limit` counts against another identity instead of the IP (for example a keyed digest
of a login email); callers pass an opaque value, never personal data in clear.

The client IP is the ASGI peer. Uvicorn replaces it with the `X-Forwarded-For` client only when the
peer is listed in `FORWARDED_ALLOW_IPS` (validated by `parse_trusted_proxies`); the default trusts no
proxy, so a direct client cannot pick its own bucket by sending the header.
"""

import ipaddress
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


class InvalidTrustedProxyError(ValueError):
    def __init__(self, entry: str) -> None:
        super().__init__(
            f'Trusted proxy {entry!r} must be an IP address or network (CIDR); "*" is not accepted.'
        )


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


def parse_trusted_proxies(raw_proxies: str) -> tuple[str, ...]:
    """Comma-separated proxy addresses or networks trusted to set `X-Forwarded-For`; empty trusts none.

    Uvicorn silently treats a malformed entry as a literal that never matches, so validate the same
    value at startup and refuse `*`, which would let any client choose its rate-limit bucket.
    """
    entries = tuple(entry.strip() for entry in raw_proxies.split(',') if entry.strip())
    for entry in entries:
        try:
            if '/' in entry:
                ipaddress.ip_network(entry)
            else:
                ipaddress.ip_address(entry)
        except ValueError as error:
            raise InvalidTrustedProxyError(entry) from error
    return entries


def client_address(request: Request) -> str:
    """Address the rate limit counts against: the peer, or the client named by a trusted proxy."""
    return request.client.host if request.client else UNKNOWN_CLIENT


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


def enforce_rate_limit(request: Request, scope: str, identity: str) -> None:
    """Count one request of `identity` against `scope`; answer 429 `error.throttled` beyond it.

    `identity` becomes part of the Redis key, so it must already be opaque (an address or a digest).
    """
    rate_limits = get_rate_limits(request)
    rate = rate_limits.rates[scope]
    window = int(time.time()) // rate.period_seconds
    key = f'{RATE_LIMIT_KEY_PREFIX}:{scope}:{identity}:{window}'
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


def rate_limited(scope: str) -> Callable[[Request], None]:
    """Dependency that counts one request against `scope` per client address."""

    def check(request: Request) -> None:
        enforce_rate_limit(request, scope, client_address(request))

    return check
