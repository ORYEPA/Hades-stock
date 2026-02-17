# Simplified Trade Form Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace the holdings input flow with a simplified BUY/SELL operation form (symbol, side, quantity, optional date), auto-resolve trade price, and show per-symbol operation breakdown.

**Architecture:** Keep `/trades` as the single write path. Extend backend trade creation to accept missing `trade_date` and missing `price`, resolving both server-side (`today()` and latest market price `<= trade_date`). In Streamlit, reuse symbol suggestions but submit simplified payloads and render operation breakdown from `/trades` data.

**Tech Stack:** FastAPI, SQLModel, Streamlit, unittest/pytest, SQLite.

**Implementation notes:**
- Apply DRY/YAGNI: do not create a new endpoint.
- Use TDD for backend and helper logic.
- If a test fails unexpectedly, apply `@systematic-debugging` before patching behavior.

---

### Task 1: Optional Date + Snapshot Auto-Price in `/trades`

**Files:**
- Modify: `tests/test_trade_endpoints.py`
- Modify: `app/models.py`
- Modify: `app/main.py`

**Step 1: Write the failing test**

```python
# tests/test_trade_endpoints.py
from app.models import Holding, PriceSnapshot, Trade


def test_post_trade_defaults_date_and_resolves_price_from_snapshot(self) -> None:
    with Session(self.engine) as session, patch.object(main, "today", return_value=date(2026, 2, 17)), patch.object(
        main, "rebuild_timeseries_from"
    ):
        session.add(PriceSnapshot(symbol="AAPL", asof=date(2026, 2, 16), price=123.45))
        session.commit()

        payload = main.TradeCreate(
            symbol="AAPL",
            side="BUY",
            quantity=2.0,
            currency="USD",
            fees=0.0,
            # trade_date omitted on purpose
            # price omitted on purpose
        )
        saved = main.create_trade(payload, session=session)

    self.assertEqual(saved["trade"]["trade_date"], "2026-02-17")
    self.assertEqual(saved["trade"]["price"], 123.45)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_trade_endpoints.py::TradeEndpointTests::test_post_trade_defaults_date_and_resolves_price_from_snapshot -v`
Expected: FAIL with missing `TradeCreate` and/or strict required fields in current `create_trade` flow.

**Step 3: Write minimal implementation**

```python
# app/models.py
class TradeCreate(SQLModel):
    symbol: str
    side: str
    trade_date: date | None = None
    quantity: float
    price: float | None = None
    currency: str = Field(default="USD")
    fees: float = Field(default=0.0)
    notes: Optional[str] = None

# app/main.py
from .models import TradeCreate


def _resolve_trade_date(requested_date: date | None) -> date:
    return requested_date or today()


def _resolve_trade_price_from_snapshots(
    session: Session,
    symbol: str,
    trade_date: date,
    provided_price: float | None,
) -> float:
    if provided_price is not None:
        return float(provided_price)

    snapshot = session.exec(
        select(PriceSnapshot)
        .where(PriceSnapshot.symbol == symbol, PriceSnapshot.asof <= trade_date)
        .order_by(PriceSnapshot.asof.desc())
    ).first()
    if snapshot:
        return float(snapshot.price)

    raise HTTPException(status_code=400, detail=f"price unavailable for {symbol} on or before {trade_date}")


@app.post("/trades")
def create_trade(trade: TradeCreate, session: Session = Depends(get_session)):
    trade_date = _resolve_trade_date(trade.trade_date)
    price = _resolve_trade_price_from_snapshots(session, symbol, trade_date, trade.price)
    ...
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_trade_endpoints.py::TradeEndpointTests::test_post_trade_defaults_date_and_resolves_price_from_snapshot -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add tests/test_trade_endpoints.py app/models.py app/main.py
git commit -m "feat: support optional trade date and snapshot auto-price"
```

### Task 2: Market-History Fallback + Clear 400 When Price Missing

**Files:**
- Modify: `tests/test_trade_endpoints.py`
- Modify: `app/main.py`

**Step 1: Write the failing tests**

```python
# tests/test_trade_endpoints.py

def test_post_trade_uses_market_history_when_snapshot_missing(self) -> None:
    with Session(self.engine) as session, patch.object(main, "rebuild_timeseries_from"), patch.object(
        main,
        "fetch_market_history",
        return_value=[
            {"asof": "2026-02-10", "price": 95.0},
            {"asof": "2026-02-14", "price": 99.0},
            {"asof": "2026-02-18", "price": 140.0},
        ],
    ):
        saved = main.create_trade(
            main.TradeCreate(
                symbol="AAPL",
                side="BUY",
                quantity=1.0,
                trade_date=date(2026, 2, 16),
                currency="USD",
            ),
            session=session,
        )

    self.assertEqual(saved["trade"]["price"], 99.0)


def test_post_trade_returns_400_when_no_price_available(self) -> None:
    with Session(self.engine) as session, patch.object(main, "fetch_market_history", return_value=[]):
        with self.assertRaises(HTTPException) as ctx:
            main.create_trade(
                main.TradeCreate(
                    symbol="AAPL",
                    side="BUY",
                    quantity=1.0,
                    trade_date=date(2026, 2, 16),
                    currency="USD",
                ),
                session=session,
            )

    self.assertEqual(ctx.exception.status_code, 400)
    self.assertIn("price unavailable", str(ctx.exception.detail))
```

**Step 2: Run tests to verify they fail**

Run: `pytest tests/test_trade_endpoints.py::TradeEndpointTests::test_post_trade_uses_market_history_when_snapshot_missing tests/test_trade_endpoints.py::TradeEndpointTests::test_post_trade_returns_400_when_no_price_available -v`
Expected: FAIL because fallback path does not exist yet.

**Step 3: Write minimal implementation**

```python
# app/main.py
from datetime import date


def _price_from_history(points: list[dict], trade_date: date) -> float | None:
    latest: tuple[date, float] | None = None
    for point in points:
        asof_raw = point.get("asof")
        price_raw = point.get("price")
        if not asof_raw or price_raw is None:
            continue
        asof = date.fromisoformat(str(asof_raw))
        if asof <= trade_date:
            candidate = (asof, float(price_raw))
            if latest is None or candidate[0] > latest[0]:
                latest = candidate
    return latest[1] if latest else None


def _resolve_trade_price(
    session: Session,
    symbol: str,
    trade_date: date,
    provided_price: float | None,
) -> float:
    snapshot_price = _resolve_trade_price_from_snapshots(session, symbol, trade_date, provided_price)
    if provided_price is not None or snapshot_price is not None:
        return float(snapshot_price)

    lookback_days = max(30, (today() - trade_date).days + 10)
    points = fetch_market_history(symbol, lookback_days)
    history_price = _price_from_history(points, trade_date)
    if history_price is not None:
        return history_price

    raise HTTPException(status_code=400, detail=f"price unavailable for {symbol} on or before {trade_date}")
```

Note: adjust `_resolve_trade_price_from_snapshots` to return `None` when no snapshot (instead of raising), so `_resolve_trade_price` can chain fallback cleanly.

**Step 4: Run tests to verify they pass**

Run: `pytest tests/test_trade_endpoints.py -v`
Expected: PASS for all trade endpoint tests.

**Step 5: Commit**

```bash
git add tests/test_trade_endpoints.py app/main.py
git commit -m "feat: fallback trade auto-price to market history"
```

### Task 3: Extract UI Helpers (Payload + Breakdown Summary)

**Files:**
- Create: `app/trade_form_helpers.py`
- Create: `tests/test_trade_form_helpers.py`

**Step 1: Write the failing tests**

```python
# tests/test_trade_form_helpers.py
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
            {"side": "BUY", "quantity": 3.0, "price": 10.0, "fees": 1.0, "trade_date": "2026-02-10", "currency": "USD"},
            {"side": "SELL", "quantity": 1.0, "price": 12.0, "fees": 0.5, "trade_date": "2026-02-11", "currency": "USD"},
        ]
        summary, rows = summarize_symbol_operations(trades)
        self.assertEqual(summary["buy_qty"], 3.0)
        self.assertEqual(summary["sell_qty"], 1.0)
        self.assertEqual(summary["net_qty"], 2.0)
        self.assertEqual(len(rows), 2)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_trade_form_helpers.py -v`
Expected: FAIL because helper module does not exist.

**Step 3: Write minimal implementation**

```python
# app/trade_form_helpers.py
from __future__ import annotations

from datetime import date


def build_simplified_trade_payload(
    symbol: str,
    side: str,
    quantity: float,
    currency: str,
    trade_date: date | None,
) -> dict:
    payload = {
        "symbol": symbol.strip().upper(),
        "side": side.strip().upper(),
        "quantity": float(quantity),
        "currency": currency.strip().upper(),
    }
    if trade_date is not None:
        payload["trade_date"] = trade_date.isoformat()
    return payload


def summarize_symbol_operations(trades: list[dict]) -> tuple[dict, list[dict]]:
    buy_qty = 0.0
    sell_qty = 0.0
    rows = []
    for trade in sorted(trades, key=lambda item: item.get("trade_date", "")):
        side = str(trade.get("side", "")).upper()
        qty = float(trade.get("quantity") or 0.0)
        price = float(trade.get("price") or 0.0)
        fees = float(trade.get("fees") or 0.0)
        total_operation = qty * price
        if side == "BUY":
            buy_qty += qty
        elif side == "SELL":
            sell_qty += qty

        rows.append(
            {
                "Fecha": trade.get("trade_date"),
                "Tipo": side,
                "Cantidad": qty,
                "Precio": price,
                "Moneda": trade.get("currency"),
                "Fees": fees,
                "Total operacion": total_operation,
            }
        )

    summary = {"buy_qty": buy_qty, "sell_qty": sell_qty, "net_qty": buy_qty - sell_qty}
    return summary, rows
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_trade_form_helpers.py -v`
Expected: PASS.

**Step 5: Commit**

```bash
git add app/trade_form_helpers.py tests/test_trade_form_helpers.py
git commit -m "test: add helpers for simplified trade form payload and summary"
```

### Task 4: Replace Holdings Inputs with Simplified Trade Form per Currency Tab

**Files:**
- Modify: `streamlit_app.py`

**Step 1: Write the failing test (helper-level behavior expected by UI)**

```python
# tests/test_trade_form_helpers.py

def test_build_payload_includes_trade_date_when_provided(self) -> None:
    payload = build_simplified_trade_payload(
        symbol="aapl",
        side="buy",
        quantity=1.0,
        currency="usd",
        trade_date=date(2026, 2, 20),
    )
    self.assertEqual(payload["trade_date"], "2026-02-20")
    self.assertEqual(payload["side"], "BUY")
    self.assertEqual(payload["currency"], "USD")
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_trade_form_helpers.py::TradeFormHelpersTests::test_build_payload_includes_trade_date_when_provided -v`
Expected: FAIL until helper behavior is implemented exactly.

**Step 3: Write minimal UI implementation**

```python
# streamlit_app.py (high-level changes)
from app.trade_form_helpers import build_simplified_trade_payload


def render_simple_trade_form(form_key: str, currency: str) -> None:
    side = st.radio("Tipo", ["BUY", "SELL"], horizontal=True, key=f"{form_key}_side")
    symbol_input = st.text_input("Symbol", key=f"{form_key}_symbol").strip().upper()
    quantity = st.number_input("Numero de titulos", min_value=0.0, step=1.0, value=0.0, key=f"{form_key}_qty")

    use_custom_date = st.checkbox("Usar fecha personalizada", value=False, key=f"{form_key}_use_date")
    selected_date = st.date_input("Fecha de operacion", value=date.today(), key=f"{form_key}_date", disabled=not use_custom_date)
    trade_date = selected_date if use_custom_date else None

    if st.button(f"Guardar {currency}", key=f"{form_key}_save"):
        payload = build_simplified_trade_payload(symbol_input, side, quantity, currency, trade_date)
        saved = post_trade(payload)
        st.success(f"Operacion guardada para {saved['trade']['symbol']} ({saved['trade']['side']}).")

# replace old render_holding_form tab calls with render_simple_trade_form
# remove old manual price/avg_cost/invested_amount inputs from the holdings area
```

**Step 4: Run verification**

Run: `pytest tests/test_trade_form_helpers.py -v && python -m py_compile streamlit_app.py`
Expected: PASS and no syntax errors.

**Step 5: Commit**

```bash
git add streamlit_app.py tests/test_trade_form_helpers.py
git commit -m "feat: simplify currency-tab trade form inputs"
```

### Task 5: Add Per-Symbol Operations Breakdown in Streamlit

**Files:**
- Modify: `streamlit_app.py`
- Modify: `app/trade_form_helpers.py`
- Modify: `tests/test_trade_form_helpers.py`

**Step 1: Write the failing test for breakdown totals/rows**

```python
# tests/test_trade_form_helpers.py

def test_summarize_operations_builds_display_rows(self) -> None:
    trades = [
        {"trade_date": "2026-02-11", "side": "SELL", "quantity": 1, "price": 12, "fees": 0.5, "currency": "USD"},
        {"trade_date": "2026-02-10", "side": "BUY", "quantity": 3, "price": 10, "fees": 1.0, "currency": "USD"},
    ]
    summary, rows = summarize_symbol_operations(trades)
    self.assertEqual(rows[0]["Fecha"], "2026-02-10")
    self.assertEqual(rows[1]["Fecha"], "2026-02-11")
    self.assertEqual(summary["net_qty"], 2.0)
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_trade_form_helpers.py::TradeFormHelpersTests::test_summarize_operations_builds_display_rows -v`
Expected: FAIL until sorting and row shaping are finalized.

**Step 3: Write minimal UI implementation**

```python
# streamlit_app.py

def load_trades(symbol: str | None = None) -> list[dict]:
    path = "/trades"
    if symbol:
        path = f"/trades?symbol={symbol.strip().upper()}"
    data = api_get(path)
    return data.get("trades", [])

# in UI section under simplified form
st.markdown("### Desglose de operaciones por simbolo")
trades_all = load_trades()
symbols = sorted({(item.get("symbol") or "").upper() for item in trades_all if item.get("symbol")})
selected_symbol = st.selectbox("Symbol", symbols, index=0 if symbols else None, key="ops_breakdown_symbol")
if selected_symbol:
    symbol_trades = load_trades(selected_symbol)
    summary, rows = summarize_symbol_operations(symbol_trades)
    k1, k2, k3 = st.columns(3)
    k1.metric("Comprado", f"{summary['buy_qty']:,.4f}")
    k2.metric("Vendido", f"{summary['sell_qty']:,.4f}")
    k3.metric("Posicion neta", f"{summary['net_qty']:,.4f}")
    st.dataframe(pd.DataFrame(rows), use_container_width=True)
```

**Step 4: Run verification**

Run: `pytest tests/test_trade_form_helpers.py -v && python -m py_compile streamlit_app.py`
Expected: PASS and no syntax errors.

**Step 5: Commit**

```bash
git add streamlit_app.py app/trade_form_helpers.py tests/test_trade_form_helpers.py
git commit -m "feat: add symbol operation breakdown table to dashboard"
```

### Task 6: Regression + Documentation Touchups

**Files:**
- Modify: `README.md`

**Step 1: Write the failing doc/test expectation (optional but explicit)**

```python
# Add a tiny assertion in tests/test_trade_endpoints.py that response includes auto-resolved price/date fields.
self.assertIn("price", saved["trade"])
self.assertIn("trade_date", saved["trade"])
```

**Step 2: Run targeted regression before docs**

Run: `pytest tests/test_trade_endpoints.py tests/test_trade_form_helpers.py -v`
Expected: PASS.

**Step 3: Update README usage section**

```markdown
- `POST /trades`
  - `price` es opcional: si no se envía, se resuelve con ultimo precio disponible `<= trade_date`
  - `trade_date` es opcional: si no se envía, se usa fecha actual
```

**Step 4: Run final quick checks**

Run: `pytest tests/test_trade_endpoints.py tests/test_trade_form_helpers.py -v && python -m py_compile streamlit_app.py app/main.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add README.md tests/test_trade_endpoints.py
# include any small final tweaks already verified
git add app/main.py streamlit_app.py app/trade_form_helpers.py tests/test_trade_form_helpers.py
git commit -m "docs: document simplified trade flow and auto-pricing behavior"
```

## Manual QA Checklist (after Task 6)

1. Open Streamlit and confirm tabs `USD/MXN` each save operations with correct `currency`.
2. Submit without custom date and verify backend stores current date.
3. Submit with custom date and verify stored date matches chosen day.
4. Validate auto-resolved price message on success.
5. Add two buys + one sell for same symbol and verify net quantity in breakdown.
6. Attempt over-sell and confirm clear validation error in UI.

