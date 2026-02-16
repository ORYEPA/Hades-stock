# Portfolio Timeseries FIFO Design

**Date:** 2026-02-16  
**Status:** Approved  
**Scope:** Replace portfolio composition donuts with time-series charts (day/month/year), support buy/sell operations with date, and fix historical value population using FIFO and automatic backfill.

## Context

Current behavior shows two issues:

1. Portfolio charts are composition donuts, not investment-vs-time charts.
2. Historical investment series is incomplete because `InvestmentValueSnapshot` is only populated when `POST /refresh` runs, not when operations are added retroactively.

Validated from current data:

- `PriceSnapshot` exists for multiple days.
- `InvestmentValueSnapshot` exists only for the latest day.
- `/performance` depends only on `InvestmentValueSnapshot`, so timeline appears incomplete.

## Product Decisions (Validated)

1. Show both views: total portfolio and per-symbol.
2. Support both buys and sells.
3. Use FIFO for cost basis.
4. Backfill historical series automatically from operation date to today.
5. Day/Month/Year selector means chart resolution (aggregation granularity), not time-window mode.

## Goals

1. Add operation ledger with dated buy/sell records.
2. Compute realized/unrealized logic with FIFO.
3. Materialize daily timeseries so UI is fast and consistent.
4. Expose total and per-symbol historical APIs with resolution controls.
5. Show where performance is gain/loss in chart rendering.

## Non-Goals

1. Replacing all existing endpoints immediately.
2. Supporting advanced tax accounting beyond FIFO.
3. Multi-broker reconciliation workflows.

## Architecture

Adopt an **evolutionary** design:

1. Keep existing `holding`-based flow for compatibility.
2. Introduce `trade` as the source of truth for dated operations.
3. Introduce materialized daily timeseries tables:
   - portfolio-level (`portfolio_timeseries`)
   - symbol-level (`symbol_timeseries`)
4. Recompute impacted dates on each trade (backfill) and after refresh for current-day consistency.

This preserves current dashboard behavior while enabling accurate historical charts.

## Data Model

### New table: `trade`

- `id` (PK)
- `symbol` (indexed)
- `side` (`BUY` or `SELL`)
- `trade_date` (indexed)
- `quantity` (float > 0)
- `price` (float >= 0)
- `currency` (`USD` or `MXN`)
- `fees` (float >= 0, default 0)
- `notes` (optional text)
- `created_at` (timestamp)

### New table: `portfolio_timeseries`

- `asof` (indexed, unique by date)
- `market_value`
- `invested_cost_fifo`
- `gain_loss`
- `pnl_state` (`GAIN`, `LOSS`, `FLAT`)
- optional dual-currency totals for UI (`market_value_usd`, `market_value_mxn`)

### New table: `symbol_timeseries`

- `asof` (indexed)
- `symbol` (indexed)
- `market_value`
- `invested_cost_fifo`
- `gain_loss`
- `quantity_open`
- unique constraint (`symbol`, `asof`)

## Core Logic

### FIFO engine

1. Sort trades by (`trade_date`, `id`).
2. `BUY`: append/open lot with remaining quantity and unit cost.
3. `SELL`: consume oldest open lots first.
4. Reject over-sell when requested sell quantity exceeds open quantity.

### Backfill algorithm

On `POST /trades`:

1. Persist trade.
2. Determine `recompute_from = trade_date`.
3. Rebuild symbol and portfolio daily rows from `recompute_from` to `today`.
4. Use daily price source from `PriceSnapshot`.
5. If daily price missing, use last known snapshot `<= asof`.
6. Upsert into timeseries tables to avoid duplicates.

### Refresh interaction

1. `POST /refresh` continues collecting latest prices.
2. After refresh, recalculate current day in timeseries for consistency.
3. If a retroactive trade was inserted, full affected backfill remains trade-driven.

## API Design

### New endpoints

1. `POST /trades`
   - Input: `symbol, side, trade_date, quantity, price, currency, fees?, notes?`
   - Output: saved trade + `{recomputed_from, recomputed_to}`
2. `GET /trades`
   - Filters: `symbol`, `from`, `to`, `side`
3. `GET /performance/portfolio`
   - Query: `resolution=day|month|year`, `from`, `to`, `currency`
   - Returns aggregated timeseries with `market_value`, `invested_cost_fifo`, `gain_loss`, `pnl_state`
4. `GET /performance/symbol/{symbol}`
   - Same response shape as portfolio endpoint, symbol scoped

### Compatibility

Keep existing `/dashboard` and `/performance` during migration. New UI can move to new endpoints incrementally.

## UI Design

Replace composition donuts with two time-series modules:

1. **Inversion total vs tiempo**
   - Resolution selector: `dia | mes | year`
   - Line 1: `market_value`
   - Line 2: `invested_cost_fifo`
   - Gain/loss indication via color or background segmentation using `pnl_state`
2. **Inversion por simbolo vs tiempo**
   - Symbol selector + same resolution selector
   - Same two-line + gain/loss visual treatment

Add operation workflow:

1. `Agregar operacion` form (`BUY`/`SELL`, symbol, date, price, quantity, currency, fees)
2. On submit, execute backfill and refresh both charts
3. `Historial de operaciones` table with filters

## Error Handling

1. Over-sell rejected with 400 and explicit message.
2. Missing prices handled by last-known-price fallback; unresolved periods produce API warning metadata.
3. Backfill is idempotent through upsert constraints.

## Testing Strategy

1. Unit tests for FIFO:
   - single buy
   - multi-buy
   - partial sell
   - sell across multiple lots
   - over-sell rejection
2. Backfill tests:
   - retroactive trade populates full daily series
   - editing trade history updates downstream dates
3. API tests:
   - `POST /trades` success and validation errors
   - portfolio and symbol performance aggregation in `day/month/year`
4. UI smoke tests:
   - day/month/year selector changes aggregation
   - gain/loss rendering toggles correctly

## Acceptance Criteria

1. Donut charts are replaced by time-series investment charts.
2. Both total-portfolio and per-symbol views exist.
3. User can register dated buys/sells.
4. Historical symbol value is populated correctly (no single-day-only series).
5. Charts clearly indicate gain/loss periods.
6. Supported resolutions: day, month, year.

