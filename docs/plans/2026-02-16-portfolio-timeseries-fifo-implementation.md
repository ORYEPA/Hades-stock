# Portfolio Timeseries + FIFO Trades Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add dated buy/sell operations with FIFO cost basis, automatically backfill historical portfolio value, and replace donut composition charts with total-vs-time and symbol-vs-time charts using day/month/year resolution.

**Architecture:** Keep existing holdings/dashboard behavior compatible, but introduce a canonical `trade` ledger and materialized daily timeseries tables for portfolio and symbol performance. Recompute impacted dates from each trade date to today, and expose new performance endpoints that aggregate by day/month/year. Update Streamlit to consume these series and show gain/loss states.

**Tech Stack:** FastAPI, SQLModel, Streamlit, pandas, unittest, SQLite.

---

Relevant skills: `@systematic-debugging`, `@api-design-principles`

### Task 1: Add Trade + Timeseries Data Models

**Files:**
- Modify: `app/models.py`
- Test: `tests/test_trade_timeseries_models.py`

**Step 1: Write the failing test**

Create `tests/test_trade_timeseries_models.py`:

```python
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
```

**Step 2: Run test to verify it fails**

Run:

```bash
.venv/bin/python -m unittest tests.test_trade_timeseries_models -v
```

Expected: FAIL with import error because `Trade`, `SymbolTimeSeries`, and `PortfolioTimeSeries` do not exist.

**Step 3: Write minimal implementation**

In `app/models.py`, add table models:

```python
class Trade(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    side: str = Field(index=True)  # BUY | SELL
    trade_date: date = Field(index=True)
    quantity: float
    price: float
    currency: str = Field(default="USD", index=True)
    fees: float = Field(default=0.0)
    notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
```

```python
class SymbolTimeSeries(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("symbol", "asof", name="uq_symbol_timeseries_symbol_asof"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True)
    asof: date = Field(index=True)
    market_value: float
    invested_cost_fifo: float
    gain_loss: float
    quantity_open: float
    pnl_state: str
```

```python
class PortfolioTimeSeries(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("asof", name="uq_portfolio_timeseries_asof"),)
    id: Optional[int] = Field(default=None, primary_key=True)
    asof: date = Field(index=True)
    market_value: float
    invested_cost_fifo: float
    gain_loss: float
    pnl_state: str
```

**Step 4: Run test to verify it passes**

Run:

```bash
.venv/bin/python -m unittest tests.test_trade_timeseries_models -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add app/models.py tests/test_trade_timeseries_models.py
git commit -m "feat: add trade and timeseries models"
```

### Task 2: Build FIFO Engine

**Files:**
- Create: `app/fifo.py`
- Test: `tests/test_fifo.py`

**Step 1: Write the failing test**

Create `tests/test_fifo.py`:

```python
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
```

**Step 2: Run test to verify it fails**

Run:

```bash
.venv/bin/python -m unittest tests.test_fifo -v
```

Expected: FAIL with `ModuleNotFoundError: No module named 'app.fifo'`.

**Step 3: Write minimal implementation**

Create `app/fifo.py`:

```python
from dataclasses import dataclass


@dataclass
class Lot:
    quantity: float
    unit_cost: float


def apply_trade(lots: list[Lot], *, side: str, quantity: float, unit_cost: float) -> list[Lot]:
    if quantity <= 0:
        raise ValueError("quantity must be > 0")
    side = side.upper()
    if side == "BUY":
        return [*lots, Lot(quantity=quantity, unit_cost=unit_cost)]
    if side != "SELL":
        raise ValueError("side must be BUY or SELL")

    remaining = quantity
    next_lots: list[Lot] = []
    for lot in lots:
        if remaining <= 0:
            next_lots.append(lot)
            continue
        if lot.quantity <= remaining:
            remaining -= lot.quantity
            continue
        next_lots.append(Lot(quantity=lot.quantity - remaining, unit_cost=lot.unit_cost))
        remaining = 0.0

    if remaining > 0:
        raise ValueError("sell quantity exceeds available position")
    return next_lots


def summarize_open_position(lots: list[Lot]) -> tuple[float, float]:
    qty = sum(lot.quantity for lot in lots)
    cost = sum(lot.quantity * lot.unit_cost for lot in lots)
    return qty, cost
```

**Step 4: Run test to verify it passes**

Run:

```bash
.venv/bin/python -m unittest tests.test_fifo -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add app/fifo.py tests/test_fifo.py
git commit -m "feat: add fifo lot engine"
```

### Task 3: Add Backfill Service for Daily Timeseries

**Files:**
- Create: `app/timeseries.py`
- Test: `tests/test_timeseries.py`

**Step 1: Write the failing test**

Create `tests/test_timeseries.py`:

```python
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
            session.add(Holding(symbol="AAPL", currency="USD", shares=0.0, avg_cost=0.0, invested_amount=0.0))
            session.add(Trade(symbol="AAPL", side="BUY", trade_date=date(2026, 2, 14), quantity=10.0, price=100.0, currency="USD", fees=0.0))
            session.add(Trade(symbol="AAPL", side="SELL", trade_date=date(2026, 2, 15), quantity=4.0, price=120.0, currency="USD", fees=0.0))
            session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 14), price=100.0))
            session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 15), price=110.0))
            session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 16), price=90.0))
            session.commit()

            rebuild_timeseries_from(session, from_date=date(2026, 2, 14), to_date=date(2026, 2, 16))

            symbol_rows = session.exec(
                select(SymbolTimeSeries).where(SymbolTimeSeries.symbol == "AAPL").order_by(SymbolTimeSeries.asof)
            ).all()
            portfolio_rows = session.exec(select(PortfolioTimeSeries).order_by(PortfolioTimeSeries.asof)).all()

        self.assertEqual(len(symbol_rows), 3)
        self.assertEqual(symbol_rows[0].gain_loss, 0.0)
        self.assertEqual(symbol_rows[1].quantity_open, 6.0)
        self.assertEqual(symbol_rows[1].gain_loss, 60.0)
        self.assertEqual(symbol_rows[2].gain_loss, -60.0)
        self.assertEqual(len(portfolio_rows), 3)
```

**Step 2: Run test to verify it fails**

Run:

```bash
.venv/bin/python -m unittest tests.test_timeseries -v
```

Expected: FAIL with missing module/function `app.timeseries.rebuild_timeseries_from`.

**Step 3: Write minimal implementation**

Create `app/timeseries.py` with:

```python
def classify_pnl(gain_loss: float) -> str:
    if gain_loss > 0:
        return "GAIN"
    if gain_loss < 0:
        return "LOSS"
    return "FLAT"
```

```python
def resolve_price_on_or_before(session: Session, symbol: str, asof: date) -> float | None:
    snap = session.exec(
        select(PriceSnapshot)
        .where(PriceSnapshot.symbol == symbol, PriceSnapshot.asof <= asof)
        .order_by(PriceSnapshot.asof.desc())
    ).first()
    return float(snap.price) if snap else None
```

```python
def rebuild_timeseries_from(session: Session, from_date: date, to_date: date | None = None) -> None:
    # 1) Load trades ordered by (trade_date, id)
    # 2) Replay FIFO state day by day per symbol
    # 3) Resolve market price for each day with last-known fallback
    # 4) Upsert SymbolTimeSeries
    # 5) Aggregate same day totals and upsert PortfolioTimeSeries
    # 6) Commit once
```

Use upsert-by-query pattern (`select(...).first()` then update-or-insert) to remain SQLite-compatible.

**Step 4: Run test to verify it passes**

Run:

```bash
.venv/bin/python -m unittest tests.test_timeseries -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add app/timeseries.py tests/test_timeseries.py
git commit -m "feat: add daily backfill for fifo timeseries"
```

### Task 4: Add `POST /trades` and `GET /trades`

**Files:**
- Modify: `app/main.py`
- Test: `tests/test_trade_endpoints.py`

**Step 1: Write the failing test**

Create `tests/test_trade_endpoints.py`:

```python
from datetime import date
import unittest
from unittest.mock import patch

from sqlmodel import Session, SQLModel, create_engine, select

import app.main as main
from app.models import Holding, Trade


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

        self.assertEqual(saved.symbol, "AAPL")
        self.assertEqual(holding.shares, 10.0)
        mocked.assert_called_once()

    def test_post_trade_rejects_oversell(self) -> None:
        with Session(self.engine) as session:
            session.add(Trade(symbol="AAPL", side="BUY", trade_date=date(2026, 2, 14), quantity=1.0, price=100.0, currency="USD", fees=0.0))
            session.commit()

            with self.assertRaises(Exception):
                main.create_trade(
                    Trade(symbol="AAPL", side="SELL", trade_date=date(2026, 2, 15), quantity=2.0, price=120.0, currency="USD", fees=0.0),
                    session=session,
                )
```

**Step 2: Run test to verify it fails**

Run:

```bash
.venv/bin/python -m unittest tests.test_trade_endpoints -v
```

Expected: FAIL with missing endpoint function `create_trade`.

**Step 3: Write minimal implementation**

In `app/main.py`:

1. Import new models and `rebuild_timeseries_from`.
2. Add helper to compute open quantity for symbol by replaying trades in FIFO order.
3. Add endpoint:

```python
@app.post("/trades")
def create_trade(trade: Trade, session: Session = Depends(get_session)):
    # normalize values
    # validate side/currency/quantity/price/fees
    # validate SELL does not exceed open qty
    # save trade
    # sync or create Holding for compatibility
    # rebuild_timeseries_from(session, trade.trade_date)
    # return trade + recompute metadata
```

4. Add listing endpoint:

```python
@app.get("/trades")
def list_trades(...):
    # apply filters symbol/from/to/side
    # order by trade_date, id
```

**Step 4: Run test to verify it passes**

Run:

```bash
.venv/bin/python -m unittest tests.test_trade_endpoints -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add app/main.py tests/test_trade_endpoints.py
git commit -m "feat: add trade endpoints with validation and backfill trigger"
```

### Task 5: Add Portfolio/Symbol Performance Endpoints with Resolution

**Files:**
- Modify: `app/main.py`
- Test: `tests/test_performance_timeseries_endpoints.py`

**Step 1: Write the failing test**

Create `tests/test_performance_timeseries_endpoints.py`:

```python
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
            session.add(PortfolioTimeSeries(asof=date(2026, 1, 31), market_value=100.0, invested_cost_fifo=90.0, gain_loss=10.0, pnl_state="GAIN"))
            session.add(PortfolioTimeSeries(asof=date(2026, 2, 1), market_value=110.0, invested_cost_fifo=90.0, gain_loss=20.0, pnl_state="GAIN"))
            session.commit()
            payload = main.performance_portfolio(resolution="month", session=session)

        self.assertEqual(payload["resolution"], "month")
        self.assertEqual(len(payload["timeline"]), 2)

    def test_symbol_performance_year_resolution_aggregates(self) -> None:
        with Session(self.engine) as session:
            session.add(SymbolTimeSeries(symbol="AAPL", asof=date(2025, 12, 31), market_value=100.0, invested_cost_fifo=90.0, gain_loss=10.0, quantity_open=1.0, pnl_state="GAIN"))
            session.add(SymbolTimeSeries(symbol="AAPL", asof=date(2026, 1, 1), market_value=120.0, invested_cost_fifo=90.0, gain_loss=30.0, quantity_open=1.0, pnl_state="GAIN"))
            session.commit()
            payload = main.performance_symbol(symbol="AAPL", resolution="year", session=session)

        self.assertEqual(payload["resolution"], "year")
        self.assertEqual(len(payload["timeline"]), 2)
```

**Step 2: Run test to verify it fails**

Run:

```bash
.venv/bin/python -m unittest tests.test_performance_timeseries_endpoints -v
```

Expected: FAIL with missing endpoint functions.

**Step 3: Write minimal implementation**

In `app/main.py`, add:

```python
def _resolution_bucket(asof: date, resolution: str) -> date:
    if resolution == "day":
        return asof
    if resolution == "month":
        return date(asof.year, asof.month, 1)
    if resolution == "year":
        return date(asof.year, 1, 1)
    raise HTTPException(status_code=400, detail="resolution must be day|month|year")
```

```python
@app.get("/performance/portfolio")
def performance_portfolio(resolution: str = Query("day"), ...):
    # load PortfolioTimeSeries rows
    # aggregate by bucket
    # return {"resolution": resolution, "timeline": [...]}
```

```python
@app.get("/performance/symbol/{symbol}")
def performance_symbol(symbol: str, resolution: str = Query("day"), ...):
    # same aggregation but symbol-scoped
```

Aggregation rule:
- `market_value`: last point in bucket
- `invested_cost_fifo`: last point in bucket
- `gain_loss`: last point in bucket
- `pnl_state`: derived from bucket gain/loss

**Step 4: Run test to verify it passes**

Run:

```bash
.venv/bin/python -m unittest tests.test_performance_timeseries_endpoints -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add app/main.py tests/test_performance_timeseries_endpoints.py
git commit -m "feat: add portfolio and symbol timeseries performance endpoints"
```

### Task 6: Integrate Refresh and Legacy Performance Compatibility

**Files:**
- Modify: `app/main.py`
- Modify: `tests/test_run_refresh.py`
- Modify: `tests/test_investment_endpoints.py`

**Step 1: Write failing tests**

Add to `tests/test_run_refresh.py`:

```python
def test_run_refresh_rebuilds_timeseries_for_today(self) -> None:
    asof = date(2026, 2, 16)
    with patch.object(main, "today", return_value=asof), patch.object(main, "fetch_price_usd", return_value=123.45), patch.object(
        main, "rebuild_timeseries_from"
    ) as mocked_rebuild:
        with Session(self.engine) as session:
            main.run_refresh(session)
    mocked_rebuild.assert_called_once()
```

Add to `tests/test_investment_endpoints.py`:

```python
def test_investment_performance_uses_portfolio_timeseries_when_available(self) -> None:
    with Session(self.engine) as session:
        session.add(PortfolioTimeSeries(asof=date(2026, 2, 15), market_value=200.0, invested_cost_fifo=180.0, gain_loss=20.0, pnl_state="GAIN"))
        session.add(PortfolioTimeSeries(asof=date(2026, 2, 16), market_value=190.0, invested_cost_fifo=180.0, gain_loss=10.0, pnl_state="GAIN"))
        session.commit()
        with patch.object(main, "today", return_value=date(2026, 2, 16)):
            payload = main.investment_performance(days=30, session=session)

    self.assertEqual(len(payload["timeline"]), 2)
    self.assertEqual(payload["timeline"][0]["market_value"], 200.0)
```

**Step 2: Run tests to verify they fail**

Run:

```bash
.venv/bin/python -m unittest tests.test_run_refresh tests.test_investment_endpoints -v
```

Expected: FAIL because refresh does not trigger backfill and `/performance` still depends only on `InvestmentValueSnapshot`.

**Step 3: Write minimal implementation**

In `app/main.py`:

1. In `run_refresh`, after `session.commit()`, call:

```python
rebuild_timeseries_from(session, from_date=asof, to_date=asof)
```

2. In `investment_performance`, first query `PortfolioTimeSeries` for requested date range; if rows exist, return them as timeline. If not, keep current fallback behavior using `InvestmentValueSnapshot`.

**Step 4: Run tests to verify they pass**

Run:

```bash
.venv/bin/python -m unittest tests.test_run_refresh tests.test_investment_endpoints -v
```

Expected: PASS.

**Step 5: Commit**

```bash
git add app/main.py tests/test_run_refresh.py tests/test_investment_endpoints.py
git commit -m "feat: refresh now syncs timeseries and performance reads new source"
```

### Task 7: Replace Donut Charts with Time-Series UI and Add Trade Form

**Files:**
- Modify: `streamlit_app.py`

**Step 1: Define failing manual checklist**

Before edits, verify the following currently fail:

```text
- There is no BUY/SELL trade form with trade date.
- There is no total-vs-time chart with day/month/year selector.
- There is no symbol-vs-time chart with day/month/year selector.
- Donut composition charts are still shown.
```

**Step 2: Implement minimal UI changes**

In `streamlit_app.py`:

1. Add API clients:

```python
def post_trade(payload: dict) -> dict:
    return api_post("/trades", payload)

def load_portfolio_performance(resolution: str) -> dict:
    return api_get(f"/performance/portfolio?resolution={resolution}")

def load_symbol_performance(symbol: str, resolution: str) -> dict:
    return api_get(f"/performance/symbol/{symbol}?resolution={resolution}")
```

2. Add `Agregar operacion` form (BUY/SELL, symbol, date, quantity, price, currency, fees).
3. Replace composition donut block with:
   - chart A: total portfolio vs time
   - chart B: selected symbol vs time
4. Add resolution control exactly as requested: `dia | mes | year`.
5. Use series `market_value` and `invested_cost_fifo` plus color cue by `pnl_state`.

**Step 3: Run syntax check**

Run:

```bash
.venv/bin/python -m py_compile streamlit_app.py
```

Expected: PASS with no syntax errors.

**Step 4: Manual smoke validation**

Run:

```bash
streamlit run streamlit_app.py
```

Verify checklist:
- Trade form submits.
- Backfilled data appears in both charts.
- Resolution toggles day/month/year correctly.
- Gain/loss state is visually distinguishable.

**Step 5: Commit**

```bash
git add streamlit_app.py
git commit -m "feat: add trade-driven timeseries charts and operation form in streamlit"
```

### Task 8: Update Docs and Run Full Verification

**Files:**
- Modify: `README.md`
- Modify: `docs/plans/2026-02-16-portfolio-timeseries-fifo-design.md` (status update only if needed)

**Step 1: Update README endpoint section**

Document:

- `POST /trades`
- `GET /trades`
- `GET /performance/portfolio`
- `GET /performance/symbol/{symbol}`
- Day/month/year resolution semantics.

**Step 2: Run full test suite**

Run:

```bash
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

Expected: PASS.

**Step 3: Final commit**

```bash
git add README.md docs/plans/2026-02-16-portfolio-timeseries-fifo-design.md
git commit -m "docs: describe trade ledger and timeseries performance endpoints"
```
