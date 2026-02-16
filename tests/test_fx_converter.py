import unittest

from app.fx_converter import convert_amount, resolve_effective_rate


class FxConverterTests(unittest.TestCase):
    def test_resolve_effective_rate_prefers_live_rate(self) -> None:
        rate, source = resolve_effective_rate(live_rate=20.0, cached_rate=19.5)
        self.assertEqual(rate, 20.0)
        self.assertEqual(source, "live")

    def test_resolve_effective_rate_uses_cached_when_live_missing(self) -> None:
        rate, source = resolve_effective_rate(live_rate=None, cached_rate=19.5)
        self.assertEqual(rate, 19.5)
        self.assertEqual(source, "cached")

    def test_resolve_effective_rate_returns_none_when_no_rate(self) -> None:
        rate, source = resolve_effective_rate(live_rate=None, cached_rate=None)
        self.assertIsNone(rate)
        self.assertEqual(source, "unavailable")

    def test_convert_amount_both_directions(self) -> None:
        self.assertAlmostEqual(convert_amount(100.0, "USD_TO_MXN", 20.0), 2000.0)
        self.assertAlmostEqual(convert_amount(2000.0, "MXN_TO_USD", 20.0), 100.0)


if __name__ == "__main__":
    unittest.main()
