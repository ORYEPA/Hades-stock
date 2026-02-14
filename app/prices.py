from datetime import date, datetime, timedelta, timezone

import httpx

from .settings import settings

BASE_URL = "https://finnhub.io/api/v1"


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


def today() -> date:
    return date.today()
