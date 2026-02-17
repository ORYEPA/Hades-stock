# Simplified Trade Form Design

**Date:** 2026-02-17
**Status:** Approved
**Scope:** Simplify the USD/MXN operation form to collect only symbol, side, quantity, and optional date; auto-resolve price and keep a per-symbol operations breakdown.

## Context

The current Streamlit holding form asks for `Ticker`, `Numero de titulos`, `Avg Cost`, and `Cantidad invertida`, then writes directly to `POST /holdings`.

Validated product direction:

1. Keep currency tabs (`USD` / `MXN`).
2. Replace this flow with operation-based writes (`POST /trades`) so holdings stay derived from the trade ledger.
3. Support both `BUY` and `SELL` from the simplified form.
4. Price must be auto-resolved from the latest available market value on or before the operation date.
5. If date is empty, use today's date.
6. Repeated operations on an existing symbol should accumulate naturally through the ledger.
7. Add a breakdown view with the full set of operations per symbol.

## Goals

1. Remove manual `avg_cost` and `invested_amount` entry from this UI flow.
2. Capture operations with minimal required input.
3. Keep FIFO validation and holding recalculation as source-of-truth behavior.
4. Improve transparency with operation breakdown by symbol.

## Non-Goals

1. Reworking FIFO accounting logic.
2. Replacing existing advanced trade form with notes/fees controls.
3. Introducing a new separate quick-trade endpoint.

## Architecture and Data Flow

### Input flow

1. User opens `USD` or `MXN` tab.
2. User enters:
   - `Symbol`
   - `Tipo` (`BUY` / `SELL`)
   - `Numero de titulos`
   - optional `Fecha de operacion`
3. UI submits to `POST /trades` with:
   - `symbol`, `side`, `quantity`, `currency`
   - `trade_date` only when provided
   - no manual `price` from this simplified form

### Backend flow

1. `POST /trades` normalizes and validates payload.
2. If `trade_date` missing, backend sets it to `today()`.
3. If `price` missing, backend resolves market price using latest available value `<= trade_date`.
4. Trade persists in ledger.
5. Existing FIFO validation and `rebuild_timeseries_from(trade_date)` execute.
6. Holding is synchronized from trade ledger (`_sync_holding_from_trade_ledger`).

## UI Design

### Simplified per-currency form

Keep tabs and change fields to:

1. `Symbol` (rename from `Ticker`)
2. `Tipo` (`BUY` / `SELL`)
3. `Numero de titulos`
4. `Fecha de operacion` (optional)
5. Submit button (`Guardar USD` / `Guardar MXN`)

Remove fields from this form:

1. `Avg Cost`
2. `Cantidad invertida`
3. Manual `Precio`

### Operations breakdown block

Add section below form: `Desglose de operaciones por simbolo`

1. Symbol selector (default to latest symbol used when available).
2. Table ordered by date with columns:
   - `Fecha`
   - `Tipo`
   - `Cantidad`
   - `Precio`
   - `Moneda`
   - `Fees`
   - `Total operacion`
3. Summary row/cards:
   - `Comprado`
   - `Vendido`
   - `Posicion neta actual`

## API and Validation Rules

## `POST /trades`

Add support for optional automatic pricing:

1. `price` optional for simplified form calls.
2. `trade_date` optional; default backend `today()`.
3. Keep existing validation:
   - `symbol` required
   - `side in {BUY, SELL}`
   - `quantity > 0`
   - `currency in {USD, MXN}`
   - `fees >= 0`
4. Keep over-sell rejection logic (FIFO ledger validation).

### Price resolution policy (`<= trade_date`)

1. First try local `PriceSnapshot` for the symbol where `asof <= trade_date`, selecting most recent.
2. If local snapshot missing, fetch market history and choose latest close `<= trade_date`.
3. If no valid value exists, return `400` with explicit message.

## Error Handling

1. Validation errors return clear field-level API messages.
2. Over-sell returns current explicit FIFO rejection.
3. Price lookup miss returns explicit `price unavailable for symbol/date` style error.
4. UI shows effective date and resolved price on success message.

## Testing Strategy

### Backend tests

1. `BUY` without `price`, with explicit `trade_date`:
   - resolves price from latest available `<= trade_date`.
2. Trade without `trade_date`:
   - backend defaults to current date.
3. `SELL` without price:
   - auto-price path works and FIFO validation still applies.
4. No historical price available:
   - endpoint returns `400` with clear error detail.

### Frontend validation (smoke)

1. Form only shows required simplified fields.
2. Currency tab determines trade currency.
3. Existing symbol receives additional operations and net position updates correctly.
4. Breakdown table shows expected per-symbol operation ledger sorted by date.

## Acceptance Criteria

1. Simplified form captures only symbol, side, quantity, and optional date.
2. Leaving date empty uses backend current date.
3. Price is auto-resolved from latest available data on or before trade date.
4. No manual `avg_cost` or `cantidad invertida` entry in this flow.
5. Repeated operations for existing symbols accumulate via ledger and reflect in positions.
6. User can inspect full operation breakdown per symbol in the UI.
