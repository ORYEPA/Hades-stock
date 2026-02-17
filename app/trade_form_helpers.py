from __future__ import annotations

from datetime import date


def build_simplified_trade_payload(
    symbol: str,
    side: str,
    quantity: float,
    currency: str,
    trade_date: date | None,
) -> dict:
    payload = {
        "symbol": symbol.strip().upper(),
        "side": side.strip().upper(),
        "quantity": float(quantity),
        "currency": currency.strip().upper(),
    }
    if trade_date is not None:
        payload["trade_date"] = trade_date.isoformat()
    return payload


def summarize_symbol_operations(trades: list[dict]) -> tuple[dict, list[dict]]:
    buy_qty = 0.0
    sell_qty = 0.0
    rows = []
    for trade in sorted(trades, key=lambda item: item.get("trade_date", "")):
        side = str(trade.get("side", "")).upper()
        qty = float(trade.get("quantity") or 0.0)
        price = float(trade.get("price") or 0.0)
        fees = float(trade.get("fees") or 0.0)
        total_operation = qty * price

        if side == "BUY":
            buy_qty += qty
        elif side == "SELL":
            sell_qty += qty

        rows.append(
            {
                "Fecha": trade.get("trade_date"),
                "Tipo": side,
                "Cantidad": qty,
                "Precio": price,
                "Moneda": trade.get("currency"),
                "Fees": fees,
                "Total operacion": total_operation,
            }
        )

    summary = {"buy_qty": buy_qty, "sell_qty": sell_qty, "net_qty": buy_qty - sell_qty}
    return summary, rows
