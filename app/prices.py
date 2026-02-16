from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlsplit, urlunsplit

import httpx

from .settings import settings

BASE_URL = "https://finnhub.io/api/v1"


def _as_float(value) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_error_text(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code if exc.response is not None else "HTTP"
        reason = exc.response.reason_phrase if exc.response is not None else "error"
        if exc.request is not None:
            parts = urlsplit(str(exc.request.url))
            sanitized_url = urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))
            return f"{status} {reason} for {sanitized_url}"
        return f"{status} {reason}"
    return str(exc)


def fetch_price_usd(symbol: str) -> float:
    if not settings.finnhub_api_key:
        raise RuntimeError("Missing FINNHUB_API_KEY environment variable")

    url = f"{BASE_URL}/quote"
    params = {"symbol": symbol, "token": settings.finnhub_api_key}
    response = httpx.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    price = data.get("c")
    if price is None:
        raise RuntimeError(f"Unexpected Finnhub response for {symbol}: {data}")

    return float(price)


def fetch_market_history(symbol: str, days: int) -> list[dict]:
    if not settings.finnhub_api_key:
        raise RuntimeError("Missing FINNHUB_API_KEY environment variable")

    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)

    url = f"{BASE_URL}/stock/candle"
    params = {
        "symbol": symbol,
        "resolution": "D",
        "from": int(start_dt.timestamp()),
        "to": int(end_dt.timestamp()),
        "token": settings.finnhub_api_key,
    }
    response = httpx.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    if data.get("s") != "ok":
        raise RuntimeError(f"Unexpected Finnhub response for {symbol}: {data}")

    times = data.get("t", [])
    closes = data.get("c", [])
    points = []
    for ts, close in zip(times, closes):
        asof = datetime.fromtimestamp(ts, tz=timezone.utc).date().isoformat()
        points.append({"asof": asof, "price": float(close)})

    return points


def fetch_usd_mxn_rate() -> float:
    if settings.usd_mxn_fallback_rate > 0:
        return settings.usd_mxn_fallback_rate

    errors: list[str] = []

    if settings.finnhub_api_key:
        rates_url = f"{BASE_URL}/forex/rates"
        rates_params = {"base": "USD", "token": settings.finnhub_api_key}
        try:
            rates_response = httpx.get(rates_url, params=rates_params, timeout=20)
            rates_response.raise_for_status()
            rates_data = rates_response.json()

            quote = rates_data.get("quote", {})
            mxn_rate = _as_float(quote.get("MXN"))
            if mxn_rate is not None and mxn_rate > 0:
                return mxn_rate
            errors.append("Finnhub forex/rates returned no MXN quote.")
        except Exception as exc:
            errors.append(f"Finnhub forex/rates failed: {_safe_error_text(exc)}")

        quote_url = f"{BASE_URL}/quote"
        for symbol in ("OANDA:USDMXN", "FX_IDC:USDMXN"):
            quote_params = {"symbol": symbol, "token": settings.finnhub_api_key}
            try:
                quote_response = httpx.get(quote_url, params=quote_params, timeout=20)
                quote_response.raise_for_status()
                quote_data = quote_response.json()
                last_price = _as_float(quote_data.get("c"))
                if last_price is not None and last_price > 0:
                    return last_price
                errors.append(f"Finnhub quote {symbol} returned no valid price.")
            except Exception as exc:
                errors.append(f"Finnhub quote {symbol} failed: {_safe_error_text(exc)}")
    else:
        errors.append("Missing FINNHUB_API_KEY environment variable.")

    # Final fallback path: public FX provider without API key.
    try:
        public_response = httpx.get(
            "https://api.frankfurter.app/latest",
            params={"from": "USD", "to": "MXN"},
            timeout=20,
        )
        public_response.raise_for_status()
        public_data = public_response.json()
        mxn_rate = _as_float((public_data.get("rates") or {}).get("MXN"))
        if mxn_rate is not None and mxn_rate > 0:
            return mxn_rate
        errors.append(f"Public FX provider returned unexpected payload: {public_data}")
    except Exception as exc:
        errors.append(f"Public FX provider failed: {_safe_error_text(exc)}")

    raise RuntimeError("Unable to fetch USD/MXN rate. " + " | ".join(errors))


def search_symbols(query: str) -> list[dict]:
    if not settings.finnhub_api_key:
        raise RuntimeError("Missing FINNHUB_API_KEY environment variable")

    url = f"{BASE_URL}/search"
    params = {"q": query, "token": settings.finnhub_api_key}
    response = httpx.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    results = data.get("result", [])
    return [
        {
            "symbol": item.get("symbol", ""),
            "description": item.get("description", ""),
            "type": item.get("type", ""),
        }
        for item in results
        if item.get("symbol")
    ]


def fetch_company_profile(symbol: str) -> dict:
    if not settings.finnhub_api_key:
        raise RuntimeError("Missing FINNHUB_API_KEY environment variable")

    url = f"{BASE_URL}/stock/profile2"
    params = {"symbol": symbol, "token": settings.finnhub_api_key}
    response = httpx.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    return {
        "symbol": symbol,
        "name": data.get("name"),
        "exchange": data.get("exchange"),
        "industry": data.get("finnhubIndustry"),
        "market_cap": data.get("marketCapitalization"),
        "share_outstanding": data.get("shareOutstanding"),
        "ipo": data.get("ipo"),
        "weburl": data.get("weburl"),
        "logo": data.get("logo"),
    }


def fetch_company_news(symbol: str, days: int) -> list[dict]:
    if not settings.finnhub_api_key:
        raise RuntimeError("Missing FINNHUB_API_KEY environment variable")

    end_dt = datetime.now(timezone.utc).date()
    start_dt = end_dt - timedelta(days=days)

    url = f"{BASE_URL}/company-news"
    params = {
        "symbol": symbol,
        "from": start_dt.isoformat(),
        "to": end_dt.isoformat(),
        "token": settings.finnhub_api_key,
    }
    response = httpx.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    news = []
    for item in data:
        news.append(
            {
                "headline": item.get("headline"),
                "source": item.get("source"),
                "url": item.get("url"),
                "datetime": item.get("datetime"),
                "summary": item.get("summary"),
            }
        )

    return news


def fetch_dividend_calendar(symbol: str, start: date, end: date) -> list[dict]:
    if not settings.finnhub_api_key:
        raise RuntimeError("Missing FINNHUB_API_KEY environment variable")

    url = f"{BASE_URL}/stock/dividend"
    params = {
        "symbol": symbol,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "token": settings.finnhub_api_key,
    }
    response = httpx.get(url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()

    if not isinstance(data, list):
        raise RuntimeError(f"Unexpected dividend response for {symbol}: {data}")

    dividends = []
    for item in data:
        if not isinstance(item, dict):
            continue
        cash_amount = _as_float(item.get("cashAmount"))
        if cash_amount is None:
            cash_amount = _as_float(item.get("amount"))
        dividends.append(
            {
                "symbol": symbol,
                "date": item.get("date"),
                "declaration_date": item.get("declarationDate"),
                "ex_date": item.get("exDate"),
                "record_date": item.get("recordDate"),
                "payment_date": item.get("paymentDate"),
                "frequency": item.get("frequency"),
                "currency": item.get("currency"),
                "cash_amount": cash_amount,
            }
        )

    return dividends


def today() -> date:
    return date.today()
