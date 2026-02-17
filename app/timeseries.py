from datetime import date, timedelta

from sqlmodel import Session, select

from .fifo import Lot, apply_trade, summarize_open_position
from .models import PortfolioTimeSeries, PriceSnapshot, SymbolTimeSeries, Trade
from .prices import today


def classify_pnl(gain_loss: float) -> str:
    if gain_loss > 0:
        return "GAIN"
    if gain_loss < 0:
        return "LOSS"
    return "FLAT"


def resolve_price_on_or_before(session: Session, symbol: str, asof: date) -> float | None:
    snapshot = session.exec(
        select(PriceSnapshot)
        .where(
            PriceSnapshot.symbol == symbol,
            PriceSnapshot.asof <= asof,
        )
        .order_by(PriceSnapshot.asof.desc())
    ).first()
    return float(snapshot.price) if snapshot else None


def _trade_to_unit_cost(trade: Trade) -> float:
    if trade.side.upper() == "BUY" and trade.quantity > 0:
        return float(trade.price) + (float(trade.fees or 0.0) / float(trade.quantity))
    return float(trade.price)


def _iter_days(from_date: date, to_date: date):
    current = from_date
    while current <= to_date:
        yield current
        current += timedelta(days=1)


def rebuild_timeseries_from(
    session: Session,
    from_date: date,
    to_date: date | None = None,
) -> None:
    end_date = to_date or today()
    if end_date < from_date:
        raise ValueError("to_date must be >= from_date")

    existing_symbol_rows = session.exec(
        select(SymbolTimeSeries).where(
            SymbolTimeSeries.asof >= from_date,
            SymbolTimeSeries.asof <= end_date,
        )
    ).all()
    for row in existing_symbol_rows:
        session.delete(row)

    existing_portfolio_rows = session.exec(
        select(PortfolioTimeSeries).where(
            PortfolioTimeSeries.asof >= from_date,
            PortfolioTimeSeries.asof <= end_date,
        )
    ).all()
    for row in existing_portfolio_rows:
        session.delete(row)

    trades = session.exec(
        select(Trade)
        .where(Trade.trade_date <= end_date)
        .order_by(Trade.symbol, Trade.trade_date, Trade.id)
    ).all()

    trades_by_symbol: dict[str, list[Trade]] = {}
    for trade in trades:
        symbol = (trade.symbol or "").upper()
        trades_by_symbol.setdefault(symbol, []).append(trade)

    portfolio_by_day: dict[date, dict[str, float]] = {
        day: {"market_value": 0.0, "invested_cost_fifo": 0.0, "gain_loss": 0.0}
        for day in _iter_days(from_date, end_date)
    }

    for symbol, symbol_trades in trades_by_symbol.items():
        lots: list[Lot] = []
        future_index = 0

        for idx, trade in enumerate(symbol_trades):
            if trade.trade_date >= from_date:
                future_index = idx
                break
            lots = apply_trade(
                lots,
                side=trade.side,
                quantity=float(trade.quantity),
                unit_cost=_trade_to_unit_cost(trade),
            )
        else:
            future_index = len(symbol_trades)

        for asof in _iter_days(from_date, end_date):
            while (
                future_index < len(symbol_trades)
                and symbol_trades[future_index].trade_date == asof
            ):
                trade = symbol_trades[future_index]
                lots = apply_trade(
                    lots,
                    side=trade.side,
                    quantity=float(trade.quantity),
                    unit_cost=_trade_to_unit_cost(trade),
                )
                future_index += 1

            quantity_open, invested_cost_fifo = summarize_open_position(lots)
            market_value = 0.0
            gain_loss = 0.0

            if quantity_open > 0:
                price = resolve_price_on_or_before(session, symbol, asof)
                if price is None:
                    continue
                market_value = float(quantity_open * price)
                gain_loss = float(market_value - invested_cost_fifo)

            session.add(
                SymbolTimeSeries(
                    symbol=symbol,
                    asof=asof,
                    market_value=float(market_value),
                    invested_cost_fifo=float(invested_cost_fifo),
                    gain_loss=float(gain_loss),
                    quantity_open=float(quantity_open),
                    pnl_state=classify_pnl(gain_loss),
                )
            )

            day_totals = portfolio_by_day[asof]
            day_totals["market_value"] += market_value
            day_totals["invested_cost_fifo"] += invested_cost_fifo
            day_totals["gain_loss"] += gain_loss

    for asof in _iter_days(from_date, end_date):
        day_totals = portfolio_by_day[asof]
        gain_loss = float(day_totals["gain_loss"])
        session.add(
            PortfolioTimeSeries(
                asof=asof,
                market_value=float(day_totals["market_value"]),
                invested_cost_fifo=float(day_totals["invested_cost_fifo"]),
                gain_loss=gain_loss,
                pnl_state=classify_pnl(gain_loss),
            )
        )

    session.commit()
