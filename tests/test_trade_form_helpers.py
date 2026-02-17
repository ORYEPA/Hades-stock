from datetime import date
import unittest

from app.trade_form_helpers import build_simplified_trade_payload, summarize_symbol_operations


class TradeFormHelpersTests(unittest.TestCase):
    def test_build_payload_omits_trade_date_when_none(self) -> None:
        payload = build_simplified_trade_payload(
            symbol="AAPL",
            side="BUY",
            quantity=2.0,
            currency="USD",
            trade_date=None,
        )
        self.assertNotIn("trade_date", payload)
        self.assertEqual(payload["symbol"], "AAPL")

    def test_summarize_operations_returns_net(self) -> None:
        trades = [
            {
                "side": "BUY",
                "quantity": 3.0,
                "price": 10.0,
                "fees": 1.0,
                "trade_date": "2026-02-10",
                "currency": "USD",
            },
            {
                "side": "SELL",
                "quantity": 1.0,
                "price": 12.0,
                "fees": 0.5,
                "trade_date": "2026-02-11",
                "currency": "USD",
            },
        ]
        summary, rows = summarize_symbol_operations(trades)
        self.assertEqual(summary["buy_qty"], 3.0)
        self.assertEqual(summary["sell_qty"], 1.0)
        self.assertEqual(summary["net_qty"], 2.0)
        self.assertEqual(len(rows), 2)


if __name__ == "__main__":
    unittest.main()
