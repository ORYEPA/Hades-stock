from datetime import date
import unittest

from sqlmodel import Session, SQLModel, create_engine, select

from app.models import Holding, PortfolioTimeSeries, PriceSnapshot, SymbolTimeSeries, Trade
from app.timeseries import rebuild_timeseries_from


class TimeSeriesBackfillTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_rebuild_timeseries_from_trade_date(self) -> None:
        with Session(self.engine) as session:
            session.add(
                Holding(
                    symbol="AAPL",
                    currency="USD",
                    shares=0.0,
                    avg_cost=0.0,
                    invested_amount=0.0,
                )
            )
            session.add(
                Trade(
                    symbol="AAPL",
                    side="BUY",
                    trade_date=date(2026, 2, 14),
                    quantity=10.0,
                    price=100.0,
                    currency="USD",
                    fees=0.0,
                )
            )
            session.add(
                Trade(
                    symbol="AAPL",
                    side="SELL",
                    trade_date=date(2026, 2, 15),
                    quantity=4.0,
                    price=120.0,
                    currency="USD",
                    fees=0.0,
                )
            )
            session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 14), price=100.0))
            session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 15), price=110.0))
            session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 16), price=90.0))
            session.commit()

            rebuild_timeseries_from(session, from_date=date(2026, 2, 14), to_date=date(2026, 2, 16))

            symbol_rows = session.exec(
                select(SymbolTimeSeries)
                .where(SymbolTimeSeries.symbol == "AAPL")
                .order_by(SymbolTimeSeries.asof)
            ).all()
            portfolio_rows = session.exec(
                select(PortfolioTimeSeries).order_by(PortfolioTimeSeries.asof)
            ).all()

        self.assertEqual(len(symbol_rows), 3)
        self.assertEqual(symbol_rows[0].gain_loss, 0.0)
        self.assertEqual(symbol_rows[1].quantity_open, 6.0)
        self.assertEqual(symbol_rows[1].gain_loss, 60.0)
        self.assertEqual(symbol_rows[2].gain_loss, -60.0)
        self.assertEqual(len(portfolio_rows), 3)


if __name__ == "__main__":
    unittest.main()
