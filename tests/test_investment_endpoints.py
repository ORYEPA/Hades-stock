from datetime import date
import unittest
from unittest.mock import patch

from sqlmodel import Session, SQLModel, create_engine

import app.main as main
from app.models import Holding, InvestmentValueSnapshot, PortfolioTimeSeries, PriceSnapshot


class InvestmentEndpointsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.engine = create_engine("sqlite://")
        SQLModel.metadata.create_all(self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()

    def test_upsert_holding_infers_titles_from_invested_amount(self) -> None:
        with Session(self.engine) as session:
            saved = main.upsert_holding(
                Holding(
                    symbol="ABC",
                    currency="USD",
                    shares=0.0,
                    avg_cost=20.0,
                    invested_amount=1000.0,
                ),
                session=session,
            )

        self.assertEqual(saved.symbol, "ABC")
        self.assertEqual(saved.shares, 50.0)
        self.assertEqual(saved.invested_amount, 1000.0)

    def test_investment_performance_aggregates_timeline(self) -> None:
        with Session(self.engine) as session:
            session.add(
                InvestmentValueSnapshot(
                    symbol="AAA",
                    asof=date(2026, 2, 15),
                    titles=1.0,
                    unit_price=100.0,
                    market_value=100.0,
                    invested_amount=80.0,
                    gain_loss=20.0,
                    gain_loss_pct=25.0,
                )
            )
            session.add(
                InvestmentValueSnapshot(
                    symbol="BBB",
                    asof=date(2026, 2, 15),
                    titles=2.0,
                    unit_price=50.0,
                    market_value=100.0,
                    invested_amount=120.0,
                    gain_loss=-20.0,
                    gain_loss_pct=-16.6667,
                )
            )
            session.add(
                InvestmentValueSnapshot(
                    symbol="AAA",
                    asof=date(2026, 2, 16),
                    titles=1.0,
                    unit_price=110.0,
                    market_value=110.0,
                    invested_amount=80.0,
                    gain_loss=30.0,
                    gain_loss_pct=37.5,
                )
            )
            session.commit()

            with patch.object(main, "today", return_value=date(2026, 2, 16)):
                payload = main.investment_performance(days=30, session=session)

        self.assertEqual(payload["days"], 30)
        self.assertEqual(len(payload["timeline"]), 2)
        first_day = payload["timeline"][0]
        self.assertEqual(first_day["asof"], "2026-02-15")
        self.assertEqual(first_day["market_value"], 200.0)
        self.assertEqual(first_day["invested_amount"], 200.0)
        self.assertEqual(first_day["gain_loss"], 0.0)

    def test_investment_performance_uses_portfolio_timeseries_when_available(self) -> None:
        with Session(self.engine) as session:
            session.add(
                PortfolioTimeSeries(
                    asof=date(2026, 2, 15),
                    market_value=200.0,
                    invested_cost_fifo=180.0,
                    gain_loss=20.0,
                    pnl_state="GAIN",
                )
            )
            session.add(
                PortfolioTimeSeries(
                    asof=date(2026, 2, 16),
                    market_value=190.0,
                    invested_cost_fifo=180.0,
                    gain_loss=10.0,
                    pnl_state="GAIN",
                )
            )
            session.commit()

            with patch.object(main, "today", return_value=date(2026, 2, 16)):
                payload = main.investment_performance(days=30, session=session)

        self.assertEqual(len(payload["timeline"]), 2)
        self.assertEqual(payload["timeline"][0]["market_value"], 200.0)
        self.assertEqual(payload["timeline"][0]["invested_amount"], 180.0)

    def test_dividends_calendar_estimates_amount(self) -> None:
        with Session(self.engine) as session:
            session.add(
                Holding(
                    symbol="DIV",
                    currency="USD",
                    shares=10.0,
                    avg_cost=10.0,
                    invested_amount=100.0,
                )
            )
            session.commit()

            fake_dividends = [
                {
                    "symbol": "DIV",
                    "date": "2026-03-01",
                    "declaration_date": "2026-02-10",
                    "ex_date": "2026-02-20",
                    "record_date": "2026-02-21",
                    "payment_date": "2026-03-10",
                    "frequency": "quarterly",
                    "currency": "USD",
                    "cash_amount": 0.5,
                }
            ]
            with patch.object(main, "today", return_value=date(2026, 2, 16)), patch.object(
                main, "fetch_dividend_calendar", return_value=fake_dividends
            ):
                payload = main.dividends_calendar(days_ahead=120, session=session)

        self.assertEqual(len(payload["events"]), 1)
        self.assertEqual(payload["events"][0]["estimated_amount"], 5.0)
        self.assertEqual(payload["total_estimated_amount"], 5.0)

    def test_dashboard_returns_total_portfolio_usd_when_fx_available(self) -> None:
        with Session(self.engine) as session:
            session.add(
                Holding(
                    symbol="USD1",
                    currency="USD",
                    shares=2.0,
                    avg_cost=10.0,
                    invested_amount=20.0,
                )
            )
            session.add(
                Holding(
                    symbol="MXN1",
                    currency="MXN",
                    shares=100.0,
                    avg_cost=2.0,
                    invested_amount=200.0,
                )
            )
            session.add(PriceSnapshot(symbol="USD1", asof=date(2026, 2, 16), price=15.0))
            session.add(PriceSnapshot(symbol="MXN1", asof=date(2026, 2, 16), price=3.0))
            session.commit()

            with patch.object(main, "today", return_value=date(2026, 2, 16)), patch.object(
                main, "fetch_usd_mxn_rate", return_value=20.0
            ):
                payload = main.dashboard(session=session)

        totals = payload["totals"]
        self.assertAlmostEqual(totals["value_usd"], 30.0)
        self.assertAlmostEqual(totals["value_mxn"], 300.0)
        self.assertAlmostEqual(totals["value_mxn_in_usd"], 15.0)
        self.assertAlmostEqual(totals["total_portfolio_usd"], 45.0)
        self.assertEqual(totals["fx_rate_source"], "live")

    def test_dashboard_sets_usd_totals_none_when_fx_unavailable(self) -> None:
        with Session(self.engine) as session:
            session.add(
                Holding(
                    symbol="USD1",
                    currency="USD",
                    shares=1.0,
                    avg_cost=10.0,
                    invested_amount=10.0,
                )
            )
            session.add(PriceSnapshot(symbol="USD1", asof=date(2026, 2, 16), price=12.0))
            session.commit()

            with patch.object(main, "today", return_value=date(2026, 2, 16)), patch.object(
                main, "fetch_usd_mxn_rate", side_effect=RuntimeError("fx unavailable")
            ):
                payload = main.dashboard(session=session)

        totals = payload["totals"]
        self.assertIsNone(totals["value_mxn_in_usd"])
        self.assertIsNone(totals["total_portfolio_usd"])
        self.assertEqual(totals["fx_rate_source"], "unavailable")
        self.assertIn("fx unavailable", totals["fx_error"])


if __name__ == "__main__":
    unittest.main()
