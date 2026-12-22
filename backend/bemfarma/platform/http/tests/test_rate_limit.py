import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from bemfarma.platform.http.rate_limit import (
    InvalidTrustedProxyError,
    client_address,
    parse_trusted_proxies,
)

CLIENT_URL = '/client'
PROXY_ADDRESS = '10.20.0.5'
BROWSER_ADDRESS = '203.0.113.7'
OTHER_BROWSER_ADDRESS = '203.0.113.8'
SPOOFED_ADDRESS = '198.51.100.99'
FORWARDED_FOR = 'X-Forwarded-For'


def client_seen_through(trusted_proxies: str, peer: str, headers: dict[str, str]) -> str:
    """Address the limiter counts when `peer` connects to uvicorn's proxy-headers middleware."""
    app = FastAPI()

    @app.get(CLIENT_URL)
    def read_client(request: Request) -> str:
        return client_address(request)

    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts=list(parse_trusted_proxies(trusted_proxies)))
    with TestClient(app, client=(peer, 50000)) as client:
        response = client.get(CLIENT_URL, headers=headers)
    body = response.json()
    assert isinstance(body, str)
    return body


def test_trusted_proxy_yields_one_key_per_forwarded_client() -> None:
    first = client_seen_through(PROXY_ADDRESS, PROXY_ADDRESS, {FORWARDED_FOR: BROWSER_ADDRESS})
    second = client_seen_through(PROXY_ADDRESS, PROXY_ADDRESS, {FORWARDED_FOR: OTHER_BROWSER_ADDRESS})

    assert (first, second) == (BROWSER_ADDRESS, OTHER_BROWSER_ADDRESS)


def test_trusted_proxy_network_counts_the_address_it_appended() -> None:
    forwarded = f'{SPOOFED_ADDRESS}, {BROWSER_ADDRESS}'

    seen = client_seen_through('10.20.0.0/24', PROXY_ADDRESS, {FORWARDED_FOR: forwarded})

    assert seen == BROWSER_ADDRESS


def test_untrusted_peer_cannot_choose_its_key_with_forwarded_for() -> None:
    seen = client_seen_through(PROXY_ADDRESS, BROWSER_ADDRESS, {FORWARDED_FOR: SPOOFED_ADDRESS})

    assert seen == BROWSER_ADDRESS


def test_no_trusted_proxy_by_default_ignores_forwarded_for() -> None:
    seen = client_seen_through('', PROXY_ADDRESS, {FORWARDED_FOR: SPOOFED_ADDRESS})

    assert seen == PROXY_ADDRESS


def test_trusted_proxies_parse_addresses_and_networks() -> None:
    assert parse_trusted_proxies(' 10.20.0.5, 10.30.0.0/16 ,::1 ') == ('10.20.0.5', '10.30.0.0/16', '::1')
    assert parse_trusted_proxies('') == ()


@pytest.mark.parametrize('raw_proxies', ['*', 'frontend', '10.20.0.5/24', '10.20.0.300'])
def test_trusted_proxies_reject_wildcards_names_and_malformed_entries(raw_proxies: str) -> None:
    with pytest.raises(InvalidTrustedProxyError):
        parse_trusted_proxies(raw_proxies)
