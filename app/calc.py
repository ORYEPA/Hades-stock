def position_value(shares: float, price: float) -> float:
    return shares * price


def unrealized_pl(shares: float, avg_cost: float, price: float) -> float:
    return shares * (price - avg_cost)


def daily_pl(shares: float, price_today: float, price_prev: float) -> float:
    return shares * (price_today - price_prev)
