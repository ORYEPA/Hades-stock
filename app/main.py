from datetime import date, timedelta

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, FastAPI, HTTPException, Query
from sqlmodel import Session, select

from .calc import daily_pl, position_value
from .db import engine, get_session, init_db
from .fifo import apply_trade, summarize_open_position
from .models import (
    Holding,
    InvestmentValueSnapshot,
    PortfolioTimeSeries,
    PriceSnapshot,
    SymbolTimeSeries,
    Trade,
    TradeCreate,
)
from .prices import (
    fetch_dividend_calendar,
    fetch_company_news,
    fetch_company_profile,
    fetch_market_history,
    fetch_price_usd,
    fetch_usd_mxn_rate,
    search_symbols,
    today,
)
from .timeseries import classify_pnl, rebuild_timeseries_from

app = FastAPI(title="Stocks Follow (MVP)")
scheduler = BackgroundScheduler()
SUPPORTED_CURRENCIES = {"USD", "MXN"}


def _resolve_titles_and_invested_amount(holding: Holding) -> tuple[float, float]:
    titles = float(holding.shares or 0.0)
    invested_amount = float(holding.invested_amount or 0.0)
    if invested_amount <= 0:
        invested_amount = titles * float(holding.avg_cost or 0.0)
    return titles, invested_amount


def _trade_unit_cost(trade: Trade) -> float:
    quantity = float(trade.quantity or 0.0)
    if trade.side.upper() == "BUY" and quantity > 0:
        return float(trade.price) + (float(trade.fees or 0.0) / quantity)
    return float(trade.price)


def _open_position_from_trades(trades: list[Trade]) -> tuple[float, float]:
    lots = []
    for trade in sorted(trades, key=lambda item: (item.trade_date, item.id or 0)):
        lots = apply_trade(
            lots,
            side=trade.side,
            quantity=float(trade.quantity),
            unit_cost=_trade_unit_cost(trade),
        )
    return summarize_open_position(lots)


def _validate_trade_ledger(existing: list[Trade], candidate: Trade) -> None:
    lots = []
    synthetic_index = (max((item.id or 0) for item in existing) + 1) if existing else 1

    staged = [*existing, candidate]
    staged.sort(
        key=lambda item: (
            item.trade_date,
            item.id if item.id is not None else synthetic_index,
        )
    )

    for trade in staged:
        lots = apply_trade(
            lots,
            side=trade.side,
            quantity=float(trade.quantity),
            unit_cost=_trade_unit_cost(trade),
        )


def _sync_holding_from_trade_ledger(session: Session, symbol: str, currency: str) -> None:
    trades = session.exec(
        select(Trade)
        .where(Trade.symbol == symbol)
        .order_by(Trade.trade_date, Trade.id)
    ).all()

    shares, invested_amount = _open_position_from_trades(trades)
    existing_holding = session.exec(select(Holding).where(Holding.symbol == symbol)).first()

    if shares <= 0:
        if existing_holding:
            session.delete(existing_holding)
        return

    avg_cost = invested_amount / shares if shares > 0 else 0.0
    if existing_holding:
        existing_holding.shares = float(shares)
        existing_holding.avg_cost = float(avg_cost)
        existing_holding.invested_amount = float(invested_amount)
        existing_holding.currency = currency
        session.add(existing_holding)
        return

    session.add(
        Holding(
            symbol=symbol,
            currency=currency,
            shares=float(shares),
            avg_cost=float(avg_cost),
            invested_amount=float(invested_amount),
        )
    )


def _resolve_trade_date(requested_date: date | None) -> date:
    return requested_date or today()


def _resolve_trade_price_from_snapshots(
    session: Session,
    symbol: str,
    trade_date: date,
    provided_price: float | None,
) -> float | None:
    if provided_price is not None:
        return float(provided_price)

    snapshot = session.exec(
        select(PriceSnapshot)
        .where(PriceSnapshot.symbol == symbol, PriceSnapshot.asof <= trade_date)
        .order_by(PriceSnapshot.asof.desc())
    ).first()
    if snapshot:
        return float(snapshot.price)
    return None


def _price_from_history(points: list[dict], trade_date: date) -> float | None:
    latest: tuple[date, float] | None = None
    for point in points:
        asof_raw = point.get("asof")
        price_raw = point.get("price")
        if not asof_raw or price_raw is None:
            continue
        try:
            asof = date.fromisoformat(str(asof_raw))
            price = float(price_raw)
        except (TypeError, ValueError):
            continue
        if asof <= trade_date and (latest is None or asof > latest[0]):
            latest = (asof, price)
    return latest[1] if latest else None


def _resolve_trade_price(
    session: Session,
    symbol: str,
    trade_date: date,
    provided_price: float | None,
) -> float:
    snapshot_price = _resolve_trade_price_from_snapshots(
        session, symbol, trade_date, provided_price
    )
    if provided_price is not None or snapshot_price is not None:
        return float(snapshot_price)

    lookback_days = max(30, (today() - trade_date).days + 10)
    points = fetch_market_history(symbol, lookback_days)
    history_price = _price_from_history(points, trade_date)
    if history_price is not None:
        return float(history_price)

    raise HTTPException(
        status_code=400,
        detail=f"price unavailable for {symbol} on or before {trade_date}",
    )


def _resolution_bucket(asof: date, resolution: str) -> date:
    if resolution == "day":
        return asof
    if resolution == "month":
        return date(asof.year, asof.month, 1)
    if resolution == "year":
        return date(asof.year, 1, 1)
    raise HTTPException(status_code=400, detail="resolution must be day|month|year")


def _aggregate_portfolio_rows(rows: list[PortfolioTimeSeries], resolution: str) -> list[dict]:
    buckets: dict[date, dict] = {}
    for row in sorted(rows, key=lambda item: item.asof):
        bucket = _resolution_bucket(row.asof, resolution)
        buckets[bucket] = {
            "asof": str(bucket),
            "market_value": float(row.market_value),
            "invested_cost_fifo": float(row.invested_cost_fifo),
            "gain_loss": float(row.gain_loss),
            "pnl_state": classify_pnl(float(row.gain_loss)),
        }
    return [buckets[key] for key in sorted(buckets.keys())]


def _aggregate_symbol_rows(rows: list[SymbolTimeSeries], resolution: str) -> list[dict]:
    buckets: dict[date, dict] = {}
    for row in sorted(rows, key=lambda item: item.asof):
        bucket = _resolution_bucket(row.asof, resolution)
        buckets[bucket] = {
            "asof": str(bucket),
            "market_value": float(row.market_value),
            "invested_cost_fifo": float(row.invested_cost_fifo),
            "gain_loss": float(row.gain_loss),
            "quantity_open": float(row.quantity_open),
            "pnl_state": classify_pnl(float(row.gain_loss)),
        }
    return [buckets[key] for key in sorted(buckets.keys())]


def run_refresh(session: Session) -> tuple[list[dict], list[dict]]:
    asof = today()
    holdings = session.exec(select(Holding)).all()

    updated = []
    errors = []
    for holding in holdings:
        titles, invested_amount = _resolve_titles_and_invested_amount(holding)
        if titles <= 0:
            errors.append(
                {
                    "symbol": holding.symbol,
                    "error": "Skipping symbol because titles/shares is 0.",
                }
            )
            continue

        try:
            price = fetch_price_usd(holding.symbol)
        except Exception as exc:
            errors.append({"symbol": holding.symbol, "error": str(exc)})
            continue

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

        market_value = position_value(titles, price)
        gain_loss = market_value - invested_amount
        gain_loss_pct = (gain_loss / invested_amount) * 100 if invested_amount > 0 else None
        investment_snapshot = session.exec(
            select(InvestmentValueSnapshot).where(
                InvestmentValueSnapshot.symbol == holding.symbol,
                InvestmentValueSnapshot.asof == asof,
            )
        ).first()
        if investment_snapshot:
            investment_snapshot.titles = titles
            investment_snapshot.unit_price = price
            investment_snapshot.market_value = market_value
            investment_snapshot.invested_amount = invested_amount
            investment_snapshot.gain_loss = gain_loss
            investment_snapshot.gain_loss_pct = gain_loss_pct
            session.add(investment_snapshot)
        else:
            session.add(
                InvestmentValueSnapshot(
                    symbol=holding.symbol,
                    asof=asof,
                    titles=titles,
                    unit_price=price,
                    market_value=market_value,
                    invested_amount=invested_amount,
                    gain_loss=gain_loss,
                    gain_loss_pct=gain_loss_pct,
                )
            )

        updated.append({"symbol": holding.symbol, "price": price, "asof": str(asof)})

    session.commit()
    rebuild_timeseries_from(session, from_date=asof, to_date=asof)
    return updated, errors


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
    currency = (holding.currency or "USD").strip().upper()
    if currency not in SUPPORTED_CURRENCIES:
        raise HTTPException(status_code=400, detail="currency must be USD or MXN")
    if holding.avg_cost < 0:
        raise HTTPException(status_code=400, detail="avg_cost must be >= 0")
    if holding.shares < 0:
        raise HTTPException(status_code=400, detail="shares must be >= 0")
    if holding.invested_amount < 0:
        raise HTTPException(status_code=400, detail="invested_amount must be >= 0")

    titles = float(holding.shares)
    invested_amount = float(holding.invested_amount or 0.0)
    if invested_amount <= 0 and titles > 0 and holding.avg_cost > 0:
        invested_amount = float(titles * holding.avg_cost)
    if titles <= 0 and invested_amount > 0 and holding.avg_cost > 0:
        titles = float(invested_amount / holding.avg_cost)
    if titles <= 0:
        raise HTTPException(
            status_code=400,
            detail="Provide shares/titles > 0, or invested_amount with avg_cost > 0.",
        )

    existing = session.exec(select(Holding).where(Holding.symbol == symbol)).first()

    if existing:
        existing.shares = titles
        existing.avg_cost = holding.avg_cost
        existing.invested_amount = invested_amount
        existing.currency = currency
        session.add(existing)
        session.commit()
        session.refresh(existing)
        return existing

    new_holding = Holding(
        symbol=symbol,
        currency=currency,
        shares=titles,
        avg_cost=holding.avg_cost,
        invested_amount=invested_amount,
    )
    session.add(new_holding)
    session.commit()
    session.refresh(new_holding)
    return new_holding


@app.get("/holdings")
def list_holdings(session: Session = Depends(get_session)):
    return session.exec(select(Holding).order_by(Holding.currency, Holding.symbol)).all()


@app.post("/trades")
def create_trade(trade: TradeCreate, session: Session = Depends(get_session)):
    symbol = (trade.symbol or "").strip().upper()
    side = (trade.side or "").strip().upper()
    currency = (trade.currency or "USD").strip().upper()

    if not symbol:
        raise HTTPException(status_code=400, detail="symbol is required")
    if side not in {"BUY", "SELL"}:
        raise HTTPException(status_code=400, detail="side must be BUY or SELL")
    if currency not in SUPPORTED_CURRENCIES:
        raise HTTPException(status_code=400, detail="currency must be USD or MXN")
    if trade.quantity <= 0:
        raise HTTPException(status_code=400, detail="quantity must be > 0")
    if trade.fees < 0:
        raise HTTPException(status_code=400, detail="fees must be >= 0")

    trade_date = _resolve_trade_date(trade.trade_date)
    price = _resolve_trade_price(session, symbol, trade_date, trade.price)
    if price < 0:
        raise HTTPException(status_code=400, detail="price must be >= 0")

    staged_trade = Trade(
        symbol=symbol,
        side=side,
        trade_date=trade_date,
        quantity=float(trade.quantity),
        price=float(price),
        currency=currency,
        fees=float(trade.fees or 0.0),
        notes=trade.notes,
    )

    existing_trades = session.exec(
        select(Trade)
        .where(Trade.symbol == symbol)
        .order_by(Trade.trade_date, Trade.id)
    ).all()
    try:
        _validate_trade_ledger(existing_trades, staged_trade)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    session.add(staged_trade)
    session.commit()
    session.refresh(staged_trade)

    _sync_holding_from_trade_ledger(session, symbol, currency)
    session.commit()

    rebuild_timeseries_from(session, from_date=staged_trade.trade_date)

    return {
        "trade": staged_trade.model_dump(mode="json"),
        "recomputed_from": str(staged_trade.trade_date),
        "recomputed_to": str(today()),
    }


@app.get("/trades")
def list_trades(
    symbol: str | None = Query(default=None),
    side: str | None = Query(default=None),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    session: Session = Depends(get_session),
):
    query = select(Trade)

    if symbol:
        query = query.where(Trade.symbol == symbol.strip().upper())
    if side:
        normalized_side = side.strip().upper()
        if normalized_side not in {"BUY", "SELL"}:
            raise HTTPException(status_code=400, detail="side must be BUY or SELL")
        query = query.where(Trade.side == normalized_side)
    if from_date:
        query = query.where(Trade.trade_date >= from_date)
    if to_date:
        query = query.where(Trade.trade_date <= to_date)

    rows = session.exec(query.order_by(Trade.trade_date, Trade.id)).all()
    return {"trades": [row.model_dump(mode="json") for row in rows]}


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
    value_snapshots = session.exec(
        select(InvestmentValueSnapshot).where(InvestmentValueSnapshot.symbol == normalized)
    ).all()
    deleted_value_snapshots = len(value_snapshots)

    for snap in snapshots:
        session.delete(snap)
    for snap in value_snapshots:
        session.delete(snap)

    session.delete(holding)
    session.commit()

    return {
        "symbol": normalized,
        "deleted_snapshots": deleted_snapshots,
        "deleted_value_snapshots": deleted_value_snapshots,
    }


@app.post("/refresh")
def refresh_prices(session: Session = Depends(get_session)):
    updated, errors = run_refresh(session)
    return {"updated": updated, "errors": errors}


@app.get("/performance")
def investment_performance(
    days: int = Query(90, ge=7, le=730),
    session: Session = Depends(get_session),
):
    from_date = today() - timedelta(days=days - 1)
    portfolio_rows = session.exec(
        select(PortfolioTimeSeries)
        .where(PortfolioTimeSeries.asof >= from_date)
        .order_by(PortfolioTimeSeries.asof)
    ).all()
    if portfolio_rows:
        timeline = [
            {
                "asof": str(row.asof),
                "market_value": float(row.market_value),
                "invested_amount": float(row.invested_cost_fifo),
                "gain_loss": float(row.gain_loss),
                "pnl_state": classify_pnl(float(row.gain_loss)),
            }
            for row in portfolio_rows
        ]
        return {
            "days": days,
            "timeline": timeline,
            "symbols": {},
        }

    snapshots = session.exec(
        select(InvestmentValueSnapshot)
        .where(InvestmentValueSnapshot.asof >= from_date)
        .order_by(InvestmentValueSnapshot.asof, InvestmentValueSnapshot.symbol)
    ).all()

    timeline_by_date: dict[str, dict] = {}
    symbol_series: dict[str, list[dict]] = {}
    for snap in snapshots:
        asof = str(snap.asof)
        aggregate = timeline_by_date.setdefault(
            asof,
            {
                "asof": asof,
                "market_value": 0.0,
                "invested_amount": 0.0,
                "gain_loss": 0.0,
            },
        )
        aggregate["market_value"] += snap.market_value
        aggregate["invested_amount"] += snap.invested_amount
        aggregate["gain_loss"] += snap.gain_loss

        symbol_series.setdefault(snap.symbol, []).append(
            {
                "asof": asof,
                "market_value": snap.market_value,
                "gain_loss": snap.gain_loss,
            }
        )

    timeline = sorted(timeline_by_date.values(), key=lambda item: item["asof"])
    return {
        "days": days,
        "timeline": timeline,
        "symbols": symbol_series,
    }


@app.get("/performance/portfolio")
def performance_portfolio(
    resolution: str = Query("day"),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    session: Session = Depends(get_session),
):
    from_filter = from_date if isinstance(from_date, date) else None
    to_filter = to_date if isinstance(to_date, date) else None

    query = select(PortfolioTimeSeries)
    if from_filter:
        query = query.where(PortfolioTimeSeries.asof >= from_filter)
    if to_filter:
        query = query.where(PortfolioTimeSeries.asof <= to_filter)
    rows = session.exec(query.order_by(PortfolioTimeSeries.asof)).all()
    return {
        "resolution": resolution,
        "timeline": _aggregate_portfolio_rows(rows, resolution),
    }


@app.get("/performance/symbol/{symbol}")
def performance_symbol(
    symbol: str,
    resolution: str = Query("day"),
    from_date: date | None = Query(default=None, alias="from"),
    to_date: date | None = Query(default=None, alias="to"),
    session: Session = Depends(get_session),
):
    from_filter = from_date if isinstance(from_date, date) else None
    to_filter = to_date if isinstance(to_date, date) else None

    normalized_symbol = symbol.strip().upper()
    query = select(SymbolTimeSeries).where(SymbolTimeSeries.symbol == normalized_symbol)
    if from_filter:
        query = query.where(SymbolTimeSeries.asof >= from_filter)
    if to_filter:
        query = query.where(SymbolTimeSeries.asof <= to_filter)
    rows = session.exec(query.order_by(SymbolTimeSeries.asof)).all()
    return {
        "symbol": normalized_symbol,
        "resolution": resolution,
        "timeline": _aggregate_symbol_rows(rows, resolution),
    }


@app.get("/dividends/calendar")
def dividends_calendar(
    days_ahead: int = Query(365, ge=30, le=730),
    session: Session = Depends(get_session),
):
    start = today()
    end = start + timedelta(days=days_ahead)
    holdings = session.exec(select(Holding)).all()

    events = []
    errors = []
    for holding in holdings:
        titles, _ = _resolve_titles_and_invested_amount(holding)
        if titles <= 0:
            continue

        try:
            dividends = fetch_dividend_calendar(holding.symbol, start, end)
        except Exception as exc:
            errors.append({"symbol": holding.symbol, "error": str(exc)})
            continue

        for dividend in dividends:
            cash_amount = dividend.get("cash_amount")
            estimated_amount = cash_amount * titles if cash_amount is not None else None
            events.append(
                {
                    "symbol": holding.symbol,
                    "currency": (holding.currency or "USD").upper(),
                    "titles": titles,
                    "date": dividend.get("date"),
                    "declaration_date": dividend.get("declaration_date"),
                    "ex_date": dividend.get("ex_date"),
                    "record_date": dividend.get("record_date"),
                    "payment_date": dividend.get("payment_date"),
                    "frequency": dividend.get("frequency"),
                    "cash_amount": cash_amount,
                    "estimated_amount": estimated_amount,
                }
            )

    def _sort_key(item: dict) -> str:
        return (
            item.get("payment_date")
            or item.get("ex_date")
            or item.get("date")
            or ""
        )

    events.sort(key=_sort_key)
    total_estimated_amount = sum(
        item["estimated_amount"] for item in events if item["estimated_amount"] is not None
    )

    return {
        "from": str(start),
        "to": str(end),
        "events": events,
        "errors": errors,
        "total_estimated_amount": total_estimated_amount,
    }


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
    total_invested = 0.0
    total_value_usd = 0.0
    total_value_mxn = 0.0

    fx_error = None
    usd_mxn_rate = None
    try:
        usd_mxn_rate = fetch_usd_mxn_rate()
    except Exception as exc:
        fx_error = str(exc)
    fx_rate_available = usd_mxn_rate is not None and usd_mxn_rate > 0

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
        currency = (holding.currency or "USD").upper()
        titles, invested_amount = _resolve_titles_and_invested_amount(holding)

        value = position_value(titles, price_today)
        upl = value - invested_amount
        dpl = daily_pl(titles, price_today, price_prev)
        gain_loss_pct = (upl / invested_amount) * 100 if invested_amount > 0 else None

        total_value += value
        total_upl += upl
        total_dpl += dpl
        total_invested += invested_amount
        if currency == "MXN":
            total_value_mxn += value
        else:
            total_value_usd += value

        if currency == "MXN":
            value_mxn_equiv = value
        elif fx_rate_available:
            value_mxn_equiv = value * usd_mxn_rate
        else:
            value_mxn_equiv = None

        rows.append(
            {
                "symbol": holding.symbol,
                "currency": currency,
                "titles": titles,
                "shares": titles,
                "avg_cost": holding.avg_cost,
                "invested_amount": invested_amount,
                "price_today": price_today,
                "value": value,
                "value_mxn_equiv": value_mxn_equiv,
                "unrealized_pl": upl,
                "gain_loss": upl,
                "gain_loss_pct": gain_loss_pct,
                "daily_pl": dpl,
            }
        )

    if fx_rate_available:
        value_usd_in_mxn = total_value_usd * usd_mxn_rate
        value_mxn_in_usd = total_value_mxn / usd_mxn_rate
        total_portfolio_usd = total_value_usd + value_mxn_in_usd
        fx_rate_source = "live"
    else:
        value_usd_in_mxn = None
        value_mxn_in_usd = None
        total_portfolio_usd = None
        fx_rate_source = "unavailable"

    if fx_rate_available:
        total_portfolio_mxn = total_value_mxn + value_usd_in_mxn
    else:
        total_portfolio_mxn = None
    total_gain_loss_pct = (total_upl / total_invested) * 100 if total_invested > 0 else None

    return {
        "asof": str(asof),
        "totals": {
            "value": total_value,
            "unrealized_pl": total_upl,
            "gain_loss": total_upl,
            "invested_amount": total_invested,
            "gain_loss_pct": total_gain_loss_pct,
            "daily_pl": total_dpl,
            "value_usd": total_value_usd,
            "value_mxn": total_value_mxn,
            "usd_mxn_rate": usd_mxn_rate,
            "fx_rate_source": fx_rate_source,
            "value_usd_in_mxn": value_usd_in_mxn,
            "value_mxn_in_usd": value_mxn_in_usd,
            "total_portfolio_mxn": total_portfolio_mxn,
            "total_portfolio_usd": total_portfolio_usd,
            "fx_error": fx_error,
        },
        "positions": sorted(rows, key=lambda item: item["symbol"]),
    }


def refresh_prices_job() -> None:
    with Session(engine) as session:
        run_refresh(session)
