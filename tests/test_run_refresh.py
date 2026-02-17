from datetime import date
import unittest
from unittest.mock import patch

from sqlmodel import Session, SQLModel, create_engine, select

import app.main as main
from app.models import Holding, InvestmentValueSnapshot, PriceSnapshot


class RunRefreshTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)

        with Session(self.engine) as session:
            session.add(Holding(symbol="OK", currency="USD", shares=1.0, avg_cost=10.0))
            session.add(Holding(symbol="BAD", currency="USD", shares=1.0, avg_cost=10.0))
            session.commit()

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_run_refresh_continues_when_one_symbol_fails(self) -> None:
        asof = date(2026, 2, 16)

        def fake_fetch_price(symbol: str) -> float:
            if symbol == "BAD":
                raise RuntimeError("quote unavailable")
            return 123.45

        with patch.object(main, "today", return_value=asof), patch.object(
            main, "fetch_price_usd", side_effect=fake_fetch_price
        ):
            with Session(self.engine) as session:
                updated, errors = main.run_refresh(session)

            updated_symbols = {row["symbol"] for row in updated}
            self.assertEqual(updated_symbols, {"OK"})
            self.assertEqual(len(errors), 1)
            self.assertEqual(errors[0]["symbol"], "BAD")
            self.assertIn("quote unavailable", errors[0]["error"])

            with Session(self.engine) as session:
                snapshots = session.exec(select(PriceSnapshot)).all()
                value_snapshots = session.exec(select(InvestmentValueSnapshot)).all()

            self.assertEqual(len(snapshots), 1)
            self.assertEqual(snapshots[0].symbol, "OK")
            self.assertEqual(snapshots[0].asof, asof)
            self.assertEqual(len(value_snapshots), 1)
            self.assertEqual(value_snapshots[0].symbol, "OK")
            self.assertEqual(value_snapshots[0].market_value, 123.45)

    def test_run_refresh_rebuilds_timeseries_for_today(self) -> None:
        asof = date(2026, 2, 16)
        with patch.object(main, "today", return_value=asof), patch.object(
            main, "fetch_price_usd", return_value=123.45
        ), patch.object(main, "rebuild_timeseries_from") as mocked_rebuild:
            with Session(self.engine) as session:
                main.run_refresh(session)

        mocked_rebuild.assert_called_once()


if __name__ == "__main__":
    unittest.main()
