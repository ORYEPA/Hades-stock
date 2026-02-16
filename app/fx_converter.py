from typing import Literal


RateSource = Literal["live", "cached", "unavailable"]
Direction = Literal["USD_TO_MXN", "MXN_TO_USD"]


def resolve_effective_rate(
    live_rate: float | None,
    cached_rate: float | None,
) -> tuple[float | None, RateSource]:
    if live_rate is not None and live_rate > 0:
        return live_rate, "live"
    if cached_rate is not None and cached_rate > 0:
        return cached_rate, "cached"
    return None, "unavailable"


def convert_amount(amount: float, direction: Direction, rate: float | None) -> float | None:
    if rate is None or rate <= 0:
        return None
    if direction == "USD_TO_MXN":
        return amount * rate
    return amount / rate
