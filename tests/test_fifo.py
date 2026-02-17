import unittest

from app.fifo import apply_trade, summarize_open_position


class FifoTests(unittest.TestCase):
    def test_fifo_consumes_oldest_lot_first(self) -> None:
        lots = []
        lots = apply_trade(lots, side="BUY", quantity=10.0, unit_cost=100.0)
        lots = apply_trade(lots, side="BUY", quantity=5.0, unit_cost=120.0)
        lots = apply_trade(lots, side="SELL", quantity=12.0, unit_cost=130.0)
        qty, cost = summarize_open_position(lots)
        self.assertEqual(qty, 3.0)
        self.assertEqual(cost, 360.0)

    def test_fifo_rejects_oversell(self) -> None:
        lots = []
        lots = apply_trade(lots, side="BUY", quantity=1.0, unit_cost=100.0)
        with self.assertRaises(ValueError):
            apply_trade(lots, side="SELL", quantity=2.0, unit_cost=120.0)


if __name__ == "__main__":
    unittest.main()
