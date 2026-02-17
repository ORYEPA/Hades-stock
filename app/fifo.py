from dataclasses import dataclass


@dataclass(frozen=True)
class Lot:
    quantity: float
    unit_cost: float


def apply_trade(lots: list[Lot], *, side: str, quantity: float, unit_cost: float) -> list[Lot]:
    if quantity <= 0:
        raise ValueError("quantity must be > 0")

    normalized_side = side.upper()
    if normalized_side == "BUY":
        return [*lots, Lot(quantity=quantity, unit_cost=unit_cost)]

    if normalized_side != "SELL":
        raise ValueError("side must be BUY or SELL")

    remaining = quantity
    next_lots: list[Lot] = []

    for lot in lots:
        if remaining <= 0:
            next_lots.append(lot)
            continue

        if lot.quantity <= remaining:
            remaining -= lot.quantity
            continue

        next_lots.append(Lot(quantity=lot.quantity - remaining, unit_cost=lot.unit_cost))
        remaining = 0.0

    if remaining > 0:
        raise ValueError("sell quantity exceeds available position")

    return next_lots


def summarize_open_position(lots: list[Lot]) -> tuple[float, float]:
    quantity = sum(lot.quantity for lot in lots)
    cost = sum(lot.quantity * lot.unit_cost for lot in lots)
    return quantity, cost
