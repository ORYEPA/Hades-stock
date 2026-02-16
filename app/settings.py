import os

from dotenv import load_dotenv
from pydantic import BaseModel

load_dotenv()


def _float_env(var_name: str, default: float = 0.0) -> float:
    raw = os.getenv(var_name, "")
    if not raw:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


class Settings(BaseModel):
    finnhub_api_key: str = os.getenv("FINNHUB_API_KEY", "")
    usd_mxn_fallback_rate: float = _float_env("USD_MXN_FALLBACK_RATE", 0.0)


settings = Settings()
