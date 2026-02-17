from datetime import date
import unittest

from sqlmodel import Session, SQLModel, create_engine

import app.main as main
from app.models import PortfolioTimeSeries, SymbolTimeSeries


class PerformanceTimeseriesEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_portfolio_performance_month_resolution_aggregates(self) -> None:
        with Session(self.engine) as session:
            session.add(
                PortfolioTimeSeries(
                    asof=date(2026, 1, 31),
                    market_value=100.0,
                    invested_cost_fifo=90.0,
                    gain_loss=10.0,
                    pnl_state="GAIN",
                )
            )
            session.add(
                PortfolioTimeSeries(
                    asof=date(2026, 2, 1),
                    market_value=110.0,
                    invested_cost_fifo=90.0,
                    gain_loss=20.0,
                    pnl_state="GAIN",
                )
            )
            session.commit()
            payload = main.performance_portfolio(resolution="month", session=session)

        self.assertEqual(payload["resolution"], "month")
        self.assertEqual(len(payload["timeline"]), 2)

    def test_symbol_performance_year_resolution_aggregates(self) -> None:
        with Session(self.engine) as session:
            session.add(
                SymbolTimeSeries(
                    symbol="AAPL",
                    asof=date(2025, 12, 31),
                    market_value=100.0,
                    invested_cost_fifo=90.0,
                    gain_loss=10.0,
                    quantity_open=1.0,
                    pnl_state="GAIN",
                )
            )
            session.add(
                SymbolTimeSeries(
                    symbol="AAPL",
                    asof=date(2026, 1, 1),
                    market_value=120.0,
                    invested_cost_fifo=90.0,
                    gain_loss=30.0,
                    quantity_open=1.0,
                    pnl_state="GAIN",
                )
            )
            session.commit()
            payload = main.performance_symbol(symbol="AAPL", resolution="year", session=session)

        self.assertEqual(payload["resolution"], "year")
        self.assertEqual(len(payload["timeline"]), 2)


if __name__ == "__main__":
    unittest.main()
