from datetime import date
import unittest

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, SQLModel, create_engine

from app.models import PortfolioTimeSeries, SymbolTimeSeries, Trade


class TradeTimeseriesModelTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_trade_persists_and_symbol_timeseries_is_unique_per_day(self) -> None:
        with Session(self.engine) as session:
            session.add(
                Trade(
                    symbol="AAPL",
                    side="BUY",
                    trade_date=date(2026, 2, 14),
                    quantity=10.0,
                    price=100.0,
                    currency="USD",
                    fees=1.0,
                )
            )
            session.add(
                SymbolTimeSeries(
                    symbol="AAPL",
                    asof=date(2026, 2, 14),
                    market_value=1000.0,
                    invested_cost_fifo=1000.0,
                    gain_loss=0.0,
                    quantity_open=10.0,
                    pnl_state="FLAT",
                )
            )
            session.commit()

            session.add(
                SymbolTimeSeries(
                    symbol="AAPL",
                    asof=date(2026, 2, 14),
                    market_value=1000.0,
                    invested_cost_fifo=1000.0,
                    gain_loss=0.0,
                    quantity_open=10.0,
                    pnl_state="FLAT",
                )
            )
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()

    def test_portfolio_timeseries_unique_by_date(self) -> None:
        with Session(self.engine) as session:
            session.add(
                PortfolioTimeSeries(
                    asof=date(2026, 2, 14),
                    market_value=1000.0,
                    invested_cost_fifo=1000.0,
                    gain_loss=0.0,
                    pnl_state="FLAT",
                )
            )
            session.commit()

            session.add(
                PortfolioTimeSeries(
                    asof=date(2026, 2, 14),
                    market_value=1000.0,
                    invested_cost_fifo=1000.0,
                    gain_loss=0.0,
                    pnl_state="FLAT",
                )
            )
            with self.assertRaises(IntegrityError):
                session.commit()
            session.rollback()


if __name__ == "__main__":
    unittest.main()
