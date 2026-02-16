from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel, UniqueConstraint


class Holding(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    currency: str = Field(default="USD", index=True)
    shares: float
    avg_cost: float
    invested_amount: float = Field(default=0.0)


class PriceSnapshot(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("symbol", "asof", name="uq_symbol_asof"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    asof: date = Field(index=True)
    price: float
    fetched_at: datetime = Field(default_factory=datetime.utcnow)


class InvestmentValueSnapshot(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("symbol", "asof", name="uq_investment_symbol_asof"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    asof: date = Field(index=True)
    titles: float
    unit_price: float
    market_value: float
    invested_amount: float
    gain_loss: float
    gain_loss_pct: Optional[float] = Field(default=None)
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
