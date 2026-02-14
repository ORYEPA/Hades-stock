from datetime import timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, FastAPI, HTTPException, Query
from sqlmodel import Session, select

from .calc import daily_pl, position_value, unrealized_pl
from .db import engine, get_session, init_db
from .models import Holding, PriceSnapshot
from .prices import (
    fetch_company_news,
    fetch_company_profile,
    fetch_market_history,
    fetch_price_usd,
    search_symbols,
    today,
)

app = FastAPI(title="Stocks Follow (MVP)")
scheduler = BackgroundScheduler()


def run_refresh(session: Session) -> list[dict]:
    asof = today()
    holdings = session.exec(select(Holding)).all()

    updated = []
    for holding in holdings:
        price = fetch_price_usd(holding.symbol)
        snapshot = session.exec(
            select(PriceSnapshot).where(
                PriceSnapshot.symbol == holding.symbol,
                PriceSnapshot.asof == asof,
            )
        ).first()

        if snapshot:
            snapshot.price = price
            session.add(snapshot)
        else:
            session.add(PriceSnapshot(symbol=holding.symbol, asof=asof, price=price))

        updated.append({"symbol": holding.symbol, "price": price, "asof": str(asof)})

    session.commit()
    return updated


@app.on_event("startup")
def on_startup() -> None:
    init_db()

    if not scheduler.running:
        scheduler.add_job(
            refresh_prices_job,
            trigger="interval",
            hours=24,
            id="refresh-prices-daily",
            replace_existing=True,
        )
        scheduler.start()


@app.on_event("shutdown")
def on_shutdown() -> None:
    if scheduler.running:
        scheduler.shutdown(wait=False)


@app.post("/holdings")
def upsert_holding(holding: Holding, session: Session = Depends(get_session)):
    symbol = holding.symbol.strip().upper()
    existing = session.exec(select(Holding).where(Holding.symbol == symbol)).first()

    if existing:
        existing.shares = holding.shares
        existing.avg_cost = holding.avg_cost
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    new_holding = Holding(symbol=symbol, shares=holding.shares, avg_cost=holding.avg_cost)
    session.add(new_holding)
    session.commit()
    session.refresh(new_holding)
    return new_holding


@app.get("/holdings")
def list_holdings(session: Session = Depends(get_session)):
    return session.exec(select(Holding).order_by(Holding.symbol)).all()


@app.delete("/holdings/{symbol}")
def delete_holding(symbol: str, session: Session = Depends(get_session)):
    normalized = symbol.strip().upper()
    holding = session.exec(select(Holding).where(Holding.symbol == normalized)).first()
    if not holding:
        raise HTTPException(status_code=404, detail="Holding not found")

    snapshots = session.exec(
        select(PriceSnapshot).where(PriceSnapshot.symbol == normalized)
    ).all()
    deleted_snapshots = len(snapshots)

    for snap in snapshots:
        session.delete(snap)

    session.delete(holding)
    session.commit()

    return {"symbol": normalized, "deleted_snapshots": deleted_snapshots}


@app.post("/refresh")
def refresh_prices(session: Session = Depends(get_session)):
    try:
        updated = run_refresh(session)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {"updated": updated}


@app.get("/history/{symbol}")
def price_history(
    symbol: str,
    days: int = Query(30, ge=1, le=366),
    session: Session = Depends(get_session),
):
    normalized = symbol.strip().upper()
    try:
        points = fetch_market_history(normalized, days)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "symbol": normalized,
        "days": days,
        "points": points,
    }


@app.get("/symbols/search")
def symbols_search(
    q: str = Query(..., min_length=1, max_length=64),
):
    try:
        results = search_symbols(q.strip())
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {"query": q, "results": results}


@app.get("/insights/{symbol}")
def stock_insights(
    symbol: str,
    news_days: int = Query(7, ge=1, le=90),
):
    normalized = symbol.strip().upper()
    errors: list[str] = []
    try:
        profile = fetch_company_profile(normalized)
    except Exception as exc:
        profile = {}
        errors.append(f"profile: {exc}")

    try:
        news = fetch_company_news(normalized, news_days)
    except Exception as exc:
        news = []
        errors.append(f"news: {exc}")

    summary_parts = []
    if profile.get("name"):
        summary_parts.append(f"{profile['name']} ({normalized})")
    else:
        summary_parts.append(normalized)
    if profile.get("industry"):
        summary_parts.append(f"industria: {profile['industry']}")
    summary = " | ".join(summary_parts)

    return {
        "symbol": normalized,
        "news_days": news_days,
        "errors": errors,
        "profile": profile,
        "summary": summary,
        "news": news[:10],
    }


@app.get("/dashboard")
def dashboard(session: Session = Depends(get_session)):
    asof = today()
    prev = asof - timedelta(days=1)

    holdings = session.exec(select(Holding)).all()

    rows = []
    total_value = 0.0
    total_upl = 0.0
    total_dpl = 0.0

    for holding in holdings:
        snap_today = session.exec(
            select(PriceSnapshot).where(
                PriceSnapshot.symbol == holding.symbol,
                PriceSnapshot.asof == asof,
            )
        ).first()
        snap_prev = session.exec(
            select(PriceSnapshot).where(
                PriceSnapshot.symbol == holding.symbol,
                PriceSnapshot.asof == prev,
            )
        ).first()

        price_today = snap_today.price if snap_today else 0.0
        price_prev = snap_prev.price if snap_prev else price_today

        value = position_value(holding.shares, price_today)
        upl = unrealized_pl(holding.shares, holding.avg_cost, price_today)
        dpl = daily_pl(holding.shares, price_today, price_prev)

        total_value += value
        total_upl += upl
        total_dpl += dpl

        rows.append(
            {
                "symbol": holding.symbol,
                "shares": holding.shares,
                "avg_cost": holding.avg_cost,
                "price_today": price_today,
                "value": value,
                "unrealized_pl": upl,
                "daily_pl": dpl,
            }
        )

    return {
        "asof": str(asof),
        "totals": {
            "value": total_value,
            "unrealized_pl": total_upl,
            "daily_pl": total_dpl,
        },
        "positions": sorted(rows, key=lambda item: item["symbol"]),
    }


def refresh_prices_job() -> None:
    with Session(engine) as session:
        run_refresh(session)
