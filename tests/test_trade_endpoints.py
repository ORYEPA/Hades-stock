from datetime import date
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlmodel import Session, SQLModel, create_engine, select

import app.main as main
from app.models import Holding, PriceSnapshot, Trade


class TradeEndpointTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_post_trade_buy_updates_holding_and_rebuilds(self) -> None:
        with Session(self.engine) as session, patch.object(main, "rebuild_timeseries_from") as mocked:
            payload = Trade(
                symbol="AAPL",
                side="BUY",
                trade_date=date(2026, 2, 14),
                quantity=10.0,
                price=100.0,
                currency="USD",
                fees=0.0,
            )
            saved = main.create_trade(payload, session=session)
            holding = session.exec(select(Holding).where(Holding.symbol == "AAPL")).first()

        self.assertEqual(saved["trade"]["symbol"], "AAPL")
        self.assertEqual(holding.shares, 10.0)
        mocked.assert_called_once()

    def test_post_trade_rejects_oversell(self) -> None:
        with Session(self.engine) as session:
            session.add(
                Trade(
                    symbol="AAPL",
                    side="BUY",
                    trade_date=date(2026, 2, 14),
                    quantity=1.0,
                    price=100.0,
                    currency="USD",
                    fees=0.0,
                )
            )
            session.commit()

            with self.assertRaises(HTTPException):
                main.create_trade(
                    Trade(
                        symbol="AAPL",
                        side="SELL",
                        trade_date=date(2026, 2, 15),
                        quantity=2.0,
                        price=120.0,
                        currency="USD",
                        fees=0.0,
                    ),
                    session=session,
                )

    def test_post_trade_defaults_date_and_resolves_price_from_snapshot(self) -> None:
        with (
            Session(self.engine) as session,
            patch.object(main, "today", return_value=date(2026, 2, 17)),
            patch.object(main, "rebuild_timeseries_from"),
        ):
            session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 16), price=123.45))
            session.commit()

            payload = main.TradeCreate(
                symbol="AAPL",
                side="BUY",
                quantity=2.0,
                currency="USD",
                fees=0.0,
            )
            saved = main.create_trade(payload, session=session)

        self.assertEqual(saved["trade"]["trade_date"], "2026-02-17")
        self.assertEqual(saved["trade"]["price"], 123.45)


if __name__ == "__main__":
    unittest.main()
