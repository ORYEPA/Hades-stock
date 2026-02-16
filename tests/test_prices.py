import unittest
from unittest.mock import patch

import httpx

import app.prices as prices


class _FakeResponse:
    def __init__(self, payload: dict | None = None, status_error: Exception | None = None) -> None:
        self._payload = payload or {}
        self._status_error = status_error

    def raise_for_status(self) -> None:
        if self._status_error is not None:
            raise self._status_error

    def json(self) -> dict:
        return self._payload


def _http_403(url: str) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", url)
    response = httpx.Response(403, request=request)
    return httpx.HTTPStatusError("403 Forbidden", request=request, response=response)


class PricesTests(unittest.TestCase):
    def test_fetch_usd_mxn_rate_falls_back_to_quote_when_rates_endpoint_forbidden(self) -> None:
        with patch.object(prices.settings, "usd_mxn_fallback_rate", 0.0), patch.object(
            prices.settings, "finnhub_api_key", "demo"
        ), patch.object(
            prices.httpx,
            "get",
            side_effect=[
                _FakeResponse(status_error=_http_403("https://finnhub.io/api/v1/forex/rates")),
                _FakeResponse(payload={"c": 17.25}),
            ],
        ) as mocked_get:
            rate = prices.fetch_usd_mxn_rate()

        self.assertEqual(rate, 17.25)
        self.assertEqual(mocked_get.call_count, 2)

    def test_fetch_usd_mxn_rate_falls_back_to_public_provider_when_finnhub_forbidden(self) -> None:
        with patch.object(prices.settings, "usd_mxn_fallback_rate", 0.0), patch.object(
            prices.settings, "finnhub_api_key", "demo"
        ), patch.object(
            prices.httpx,
            "get",
            side_effect=[
                _FakeResponse(status_error=_http_403("https://finnhub.io/api/v1/forex/rates?token=secret")),
                _FakeResponse(status_error=_http_403("https://finnhub.io/api/v1/quote?symbol=OANDA:USDMXN&token=secret")),
                _FakeResponse(status_error=_http_403("https://finnhub.io/api/v1/quote?symbol=FX_IDC:USDMXN&token=secret")),
                _FakeResponse(payload={"rates": {"MXN": 17.41}}),
            ],
        ) as mocked_get:
            rate = prices.fetch_usd_mxn_rate()

        self.assertEqual(rate, 17.41)
        self.assertEqual(mocked_get.call_count, 4)


if __name__ == "__main__":
    unittest.main()
