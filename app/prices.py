from datetime import date, datetime, timedelta
from urllib.parse import urlsplit, urlunsplit

import httpx

from .settings import settings

BASE_URL = "https://financialmodelingprep.com/stable"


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


def _require_fmp_key() -> str:
    if not settings.fmp_api_key:
        raise RuntimeError("Missing FMP_API_KEY environment variable")
    return settings.fmp_api_key


def _fmp_get(path: str, params: dict | None = None):
    url = f"{BASE_URL}{path}"
    request_params = dict(params or {})
    request_params["apikey"] = _require_fmp_key()
    try:
        response = httpx.get(url, params=request_params, timeout=20)
        response.raise_for_status()
        return response.json()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(_safe_error_text(exc)) from exc
    except httpx.HTTPError as exc:
        raise RuntimeError(_safe_error_text(exc)) from exc
    except ValueError as exc:
        raise RuntimeError(f"Unexpected non-JSON response from FMP for {path}") from exc


def _iter_rows(payload) -> list[dict]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if isinstance(payload, dict):
        for key in ("historical", "results", "data", "news", "dividends", "profile"):
            candidate = payload.get(key)
            if isinstance(candidate, list):
                return [item for item in candidate if isinstance(item, dict)]
    return []


def _first_row(payload) -> dict:
    rows = _iter_rows(payload)
    if rows:
        return rows[0]
    if isinstance(payload, dict):
        return payload
    return {}


def fetch_price_usd(symbol: str) -> float:
    data = _fmp_get("/quote", {"symbol": symbol})
    quote = _first_row(data)
    price = _as_float(quote.get("price"))
    if price is None:
        price = _as_float(quote.get("close"))
    if price is None:
        price = _as_float(quote.get("c"))
    if price is None:
        raise RuntimeError(f"Unexpected FMP quote response for {symbol}: {data}")
    return price


def fetch_market_history(symbol: str, days: int) -> list[dict]:
    end_dt = datetime.utcnow().date()
    start_dt = end_dt - timedelta(days=days)

    data = _fmp_get(
        "/historical-price-eod/full",
        {"symbol": symbol, "from": start_dt.isoformat(), "to": end_dt.isoformat()},
    )
    rows = _iter_rows(data)

    points = []
    for item in rows:
        asof = item.get("date")
        close = _as_float(item.get("close"))
        if asof and close is not None:
            points.append({"asof": str(asof), "price": close})

    points.sort(key=lambda item: item["asof"])
    return points


def fetch_usd_mxn_rate() -> float:
    if settings.usd_mxn_fallback_rate > 0:
        return settings.usd_mxn_fallback_rate

    errors: list[str] = []

    if settings.fmp_api_key:
        try:
            quote = _first_row(_fmp_get("/quote", {"symbol": "USDMXN"}))
            mxn_rate = _as_float(quote.get("price"))
            if mxn_rate is None:
                mxn_rate = _as_float(quote.get("close"))
            if mxn_rate is None:
                mxn_rate = _as_float(quote.get("c"))
            if mxn_rate is not None and mxn_rate > 0:
                return mxn_rate
            errors.append("FMP quote USDMXN returned no valid price.")
        except Exception as exc:
            errors.append(f"FMP quote USDMXN failed: {exc}")
    else:
        errors.append("Missing FMP_API_KEY environment variable.")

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
    data = _fmp_get("/search-symbol", {"query": query, "limit": 12})
    results = _iter_rows(data)

    return [
        {
            "symbol": item.get("symbol", ""),
            "description": item.get("name", ""),
            "type": item.get("exchange", "") or item.get("exchangeShortName", ""),
        }
        for item in results
        if item.get("symbol")
    ]


def fetch_company_profile(symbol: str) -> dict:
    data = _fmp_get("/profile", {"symbol": symbol})
    profile = _first_row(data)

    return {
        "symbol": symbol,
        "name": profile.get("companyName") or profile.get("name"),
        "exchange": profile.get("exchangeShortName") or profile.get("exchange"),
        "industry": profile.get("industry"),
        "market_cap": profile.get("mktCap") or profile.get("marketCap"),
        "share_outstanding": profile.get("sharesOutstanding") or profile.get("shareOutstanding"),
        "ipo": profile.get("ipoDate") or profile.get("ipo"),
        "weburl": profile.get("website") or profile.get("weburl"),
        "logo": profile.get("image") or profile.get("logo"),
    }


def fetch_company_news(symbol: str, days: int) -> list[dict]:
    end_dt = datetime.utcnow().date()
    start_dt = end_dt - timedelta(days=days)

    data = _fmp_get(
        "/news/stock",
        {
            "symbols": symbol,
            "from": start_dt.isoformat(),
            "to": end_dt.isoformat(),
            "limit": 30,
        },
    )
    rows = _iter_rows(data)

    news = []
    for item in rows:
        news.append(
            {
                "headline": item.get("title") or item.get("headline"),
                "source": item.get("site") or item.get("source"),
                "url": item.get("url"),
                "datetime": item.get("publishedDate") or item.get("date") or item.get("datetime"),
                "summary": item.get("text") or item.get("summary"),
            }
        )

    return news


def fetch_dividend_calendar(symbol: str, start: date, end: date) -> list[dict]:
    data = _fmp_get(
        "/dividends",
        {"symbol": symbol, "from": start.isoformat(), "to": end.isoformat()},
    )
    rows = _iter_rows(data)

    dividends = []
    for item in rows:
        cash_amount = _as_float(item.get("dividend"))
        if cash_amount is None:
            cash_amount = _as_float(item.get("adjDividend"))
        if cash_amount is None:
            cash_amount = _as_float(item.get("amount"))
        event_date = item.get("date") or item.get("exDate")
        dividends.append(
            {
                "symbol": symbol,
                "date": event_date,
                "declaration_date": item.get("declarationDate"),
                "ex_date": item.get("exDate") or event_date,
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
