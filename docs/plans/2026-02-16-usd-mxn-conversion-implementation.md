# USD/MXN Conversion Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add bidirectional USD/MXN conversion in Streamlit and expose dashboard totals in both currencies with resilient FX fallback semantics.

**Architecture:** Keep `GET /dashboard` as the single source of truth and extend only additive fields in `totals`. Add small pure helper functions for FX-rate selection and conversion, then wire Streamlit UI to use live rate first and session-cached last-valid rate second.

**Tech Stack:** FastAPI, SQLModel, Streamlit, pandas, httpx, Python `unittest`.

---

Relevant skills: `@api-design-principles`, `@brainstorming`

### Task 1: Add Failing Backend Test for FX-Available USD Totals

**Files:**
- Modify: `tests/test_investment_endpoints.py`
- Modify (later in task): `app/main.py`

**Step 1: Write the failing test**

Add this test in `tests/test_investment_endpoints.py`:

```python
def test_dashboard_returns_total_portfolio_usd_when_fx_available(self) -> None:
    with Session(self.engine) as session:
        session.add(Holding(symbol="USD1", currency="USD", shares=2.0, avg_cost=10.0, invested_amount=20.0))
        session.add(Holding(symbol="MXN1", currency="MXN", shares=100.0, avg_cost=2.0, invested_amount=200.0))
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
```

**Step 2: Run test to verify it fails**

Run:

```bash
python -m unittest tests.test_investment_endpoints.InvestmentEndpointsTests.test_dashboard_returns_total_portfolio_usd_when_fx_available -v
```

Expected: FAIL with missing key (`value_mxn_in_usd` or `total_portfolio_usd`) or wrong value.

**Step 3: Write minimal implementation**

In `app/main.py` inside `dashboard()`:

- Add `value_mxn_in_usd` and `total_portfolio_usd` calculations.
- Add `fx_rate_source` value.

Minimal implementation shape:

```python
if usd_mxn_rate and usd_mxn_rate > 0:
    value_usd_in_mxn = total_value_usd * usd_mxn_rate
    value_mxn_in_usd = total_value_mxn / usd_mxn_rate
    total_portfolio_mxn = total_value_mxn + value_usd_in_mxn
    total_portfolio_usd = total_value_usd + value_mxn_in_usd
    fx_rate_source = "live"
else:
    value_usd_in_mxn = None
    value_mxn_in_usd = None
    total_portfolio_mxn = None
    total_portfolio_usd = None
    fx_rate_source = "unavailable"
```

And include new fields in `return {"totals": ...}`.

**Step 4: Run test to verify it passes**

Run the same command from Step 2.

Expected: PASS.

**Step 5: Commit**

```bash
git add tests/test_investment_endpoints.py app/main.py
git commit -m "feat: add dashboard usd totals when fx is available"
```

### Task 2: Add Failing Backend Test for FX-Unavailable Behavior

**Files:**
- Modify: `tests/test_investment_endpoints.py`
- Modify (if needed): `app/main.py`

**Step 1: Write the failing test**

Add this test:

```python
def test_dashboard_sets_usd_totals_none_when_fx_unavailable(self) -> None:
    with Session(self.engine) as session:
        session.add(Holding(symbol="USD1", currency="USD", shares=1.0, avg_cost=10.0, invested_amount=10.0))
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
```

**Step 2: Run test to verify it fails**

Run:

```bash
python -m unittest tests.test_investment_endpoints.InvestmentEndpointsTests.test_dashboard_sets_usd_totals_none_when_fx_unavailable -v
```

Expected: FAIL until fallback fields are correctly returned.

**Step 3: Write minimal implementation**

In `app/main.py` ensure:

- `fx_error` preserves exception message.
- `fx_rate_source == "unavailable"` when rate fetch fails or invalid.
- New fields are always present in response with `None` when unavailable.

**Step 4: Run backend test suite**

Run:

```bash
python -m unittest tests.test_investment_endpoints tests.test_run_refresh -v
```

Expected: PASS for all tests.

**Step 5: Commit**

```bash
git add tests/test_investment_endpoints.py app/main.py
git commit -m "test: cover dashboard behavior when fx rate is unavailable"
```

### Task 3: Add Pure FX Helper Module with Unit Tests (for UI Fallback Logic)

**Files:**
- Create: `app/fx_converter.py`
- Create: `tests/test_fx_converter.py`

**Step 1: Write the failing tests**

Create `tests/test_fx_converter.py`:

```python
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
```

**Step 2: Run test to verify it fails**

Run:

```bash
python -m unittest tests.test_fx_converter -v
```

Expected: FAIL (`ModuleNotFoundError: No module named 'app.fx_converter'`).

**Step 3: Write minimal implementation**

Create `app/fx_converter.py`:

```python
from typing import Literal


RateSource = Literal["live", "cached", "unavailable"]
Direction = Literal["USD_TO_MXN", "MXN_TO_USD"]


def resolve_effective_rate(
    live_rate: float | None,
    cached_rate: float | None,
) -> tuple[float | None, RateSource]:
    if live_rate is not None and live_rate > 0:
        return live_rate, "live"
    if cached_rate is not None and cached_rate > 0:
        return cached_rate, "cached"
    return None, "unavailable"


def convert_amount(amount: float, direction: Direction, rate: float | None) -> float | None:
    if rate is None or rate <= 0:
        return None
    if direction == "USD_TO_MXN":
        return amount * rate
    return amount / rate
```

**Step 4: Run test to verify it passes**

Run:

```bash
python -m unittest tests.test_fx_converter -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add app/fx_converter.py tests/test_fx_converter.py
git commit -m "feat: add fx converter helper with fallback logic"
```

### Task 4: Wire Streamlit Converter and Dual-Currency Total Display

**Files:**
- Modify: `streamlit_app.py`
- Modify: `README.md`

**Step 1: Write failing expectation (manual acceptance checklist)**

Define this checklist in your working notes before coding:

```text
- Converter block exists with direction + amount inputs.
- Uses live rate first.
- Uses cached session rate when live rate missing.
- Shows clear source badge/message (live/cached/unavailable).
- Shows Total USD KPI from totals.total_portfolio_usd.
- Shows N/A when USD total is unavailable.
```

**Step 2: Run current tests/smoke to establish baseline**

Run:

```bash
python -m unittest tests.test_investment_endpoints tests.test_run_refresh tests.test_fx_converter -v
python -m compileall app/main.py streamlit_app.py app/fx_converter.py
```

Expected: PASS (tests) and successful compilation.

**Step 3: Write minimal implementation in `streamlit_app.py`**

- Import helper functions:

```python
from app.fx_converter import convert_amount, resolve_effective_rate
```

- After loading `totals`, maintain session cache:

```python
if "last_usd_mxn_rate" not in st.session_state:
    st.session_state["last_usd_mxn_rate"] = None
if "last_usd_mxn_asof" not in st.session_state:
    st.session_state["last_usd_mxn_asof"] = None

live_rate = totals.get("usd_mxn_rate")
if live_rate is not None and live_rate > 0:
    st.session_state["last_usd_mxn_rate"] = live_rate
    st.session_state["last_usd_mxn_asof"] = dashboard.get("asof")

effective_rate, fx_source = resolve_effective_rate(
    live_rate=live_rate,
    cached_rate=st.session_state.get("last_usd_mxn_rate"),
)
```

- Add converter UI section and result rendering with source message.
- Add/adjust KPI card to display `totals.get("total_portfolio_usd")`.

**Step 4: Verify implementation**

Run:

```bash
python -m unittest tests.test_investment_endpoints tests.test_run_refresh tests.test_fx_converter -v
python -m compileall app/main.py streamlit_app.py app/fx_converter.py
```

Then run manual app check:

```bash
streamlit run streamlit_app.py
```

Expected: converter and dual totals visible; fallback works when live FX is absent.

**Step 5: Commit**

```bash
git add streamlit_app.py README.md
git commit -m "feat: add streamlit usd-mxn converter and dual totals"
```

### Task 5: Final Regression and Delivery Notes

**Files:**
- Modify: `README.md` (if any usage note missing)

**Step 1: Write final verification checklist**

```text
- /dashboard includes value_mxn_in_usd, total_portfolio_usd, fx_rate_source.
- Existing clients still read old fields unchanged.
- Streamlit handles live, cached, and unavailable FX states.
- Test suite green.
```

**Step 2: Run full verification commands**

```bash
python -m unittest tests.test_investment_endpoints tests.test_run_refresh tests.test_fx_converter -v
```

Expected: all PASS.

**Step 3: Capture API response sample for PR notes**

```bash
curl -s http://127.0.0.1:8000/dashboard
```

Expected: `totals` contains both new fields and source flag.

**Step 4: Final docs touch-up**

Ensure README endpoint description includes new `totals` fields for `/dashboard`.

**Step 5: Commit**

```bash
git add README.md
git commit -m "docs: document dashboard dual-currency totals"
```
