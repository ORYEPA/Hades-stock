from datetime import date, datetime
from typing import Optional

from sqlmodel import Field, SQLModel, UniqueConstraint


class Holding(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    shares: float
    avg_cost: float


class PriceSnapshot(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("symbol", "asof", name="uq_symbol_asof"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    asof: date = Field(index=True)
    price: float
    fetched_at: datetime = Field(default_factory=datetime.utcnow)
