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


class Trade(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    side: str = Field(index=True)
    trade_date: date = Field(index=True)
    quantity: float
    price: float
    currency: str = Field(default="USD", index=True)
    fees: float = Field(default=0.0)
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TradeCreate(SQLModel):
    symbol: str
    side: str
    trade_date: Optional[date] = None
    quantity: float
    price: Optional[float] = None
    currency: str = Field(default="USD")
    fees: float = Field(default=0.0)
    notes: Optional[str] = None


class SymbolTimeSeries(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("symbol", "asof", name="uq_symbol_timeseries_symbol_asof"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    asof: date = Field(index=True)
    market_value: float
    invested_cost_fifo: float
    gain_loss: float
    quantity_open: float
    pnl_state: str


class PortfolioTimeSeries(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("asof", name="uq_portfolio_timeseries_asof"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    asof: date = Field(index=True)
    market_value: float
    invested_cost_fifo: float
    gain_loss: float
    pnl_state: str
