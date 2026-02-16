# USD/MXN Conversion Design

**Date:** 2026-02-16
**Status:** Approved
**Scope:** Extend dashboard API and Streamlit UI to show totals in both currencies and add a bidirectional USD/MXN converter.

## Context

The current system already exposes `usd_mxn_rate`, `value_usd`, `value_mxn`, and `total_portfolio_mxn` in `GET /dashboard`. The Streamlit app shows partial conversion information, but it does not provide:

1. A clear free-form converter (USD <-> MXN).
2. A complete total view in both currencies with explicit fallback behavior.

## Goals

1. Keep `GET /dashboard` as the source of truth.
2. Preserve backward compatibility for existing clients.
3. Add explicit derived totals in both currencies.
4. Add a Streamlit converter with resilient UX when live FX is unavailable.

## Non-Goals

1. Introducing a new FX endpoint.
2. Adding manual FX override in UI.
3. Changing existing request payload formats.

## API Design

### Endpoint

- Keep endpoint: `GET /dashboard`
- Extend only response `totals` fields.

### Additions to `totals`

- `value_mxn_in_usd: float | null`
- `total_portfolio_usd: float | null`
- `fx_rate_source: "live" | "unavailable"`

### Existing fields kept unchanged

- `usd_mxn_rate`
- `value_usd_in_mxn`
- `total_portfolio_mxn`
- `fx_error`
- All other existing totals and positions fields.

### Calculation Rules

If `usd_mxn_rate` is available and `> 0`:

- `value_mxn_in_usd = value_mxn / usd_mxn_rate`
- `total_portfolio_usd = value_usd + value_mxn_in_usd`
- `fx_rate_source = "live"`

If `usd_mxn_rate` is unavailable:

- `value_mxn_in_usd = null`
- `total_portfolio_usd = null`
- `fx_rate_source = "unavailable"`
- `fx_error` remains populated as today.

## UI Design (Streamlit)

### Converter Block

Add a new section in the main dashboard:

- Title: `Conversor USD/MXN`
- Controls:
  - Direction: `USD -> MXN` or `MXN -> USD`
  - Amount input (numeric)
- Result shown immediately based on effective rate.

### Effective FX Rate Strategy

Priority order:

1. Live backend rate: `dashboard.totals.usd_mxn_rate`
2. Cached session rate: `st.session_state["last_usd_mxn_rate"]`

Cache update rule:

- Whenever live rate exists and is valid, store it in session with `asof` from dashboard.

Behavior:

- If live rate exists: show `FX: live`.
- If live missing but cache exists: show warning that cached last valid rate is being used.
- If neither exists: disable conversion output and show clear error.

### KPI/Portfolio Totals Display

- Keep current KPI cards.
- Display both totals clearly:
  - `Total MXN` from `total_portfolio_mxn`.
  - `Total USD` from new `total_portfolio_usd`.
- If `total_portfolio_usd` is null, show `N/A` and keep FX warning visible.

## Error Handling

### Backend

- `GET /dashboard` must not fail when FX service fails.
- FX failures continue surfacing through `fx_error`.
- New derived USD fields return `null` when FX unavailable.

### Frontend

- Converter works with live or cached rate.
- Converter clearly indicates source of rate.
- No silent fallback to arbitrary constants.

## Testing Strategy

### Backend tests (`tests/test_investment_endpoints.py`)

1. Add test for `/dashboard` derived USD fields when FX exists:
   - `value_mxn_in_usd` computed.
   - `total_portfolio_usd` computed.
   - `fx_rate_source == "live"`.

2. Add test for FX-unavailable case:
   - `value_mxn_in_usd is None`
   - `total_portfolio_usd is None`
   - `fx_rate_source == "unavailable"`
   - `fx_error` present.

### Frontend validation

- Manual verification in Streamlit:
  - Live rate path.
  - Cached rate path after simulated live failure.
  - No-rate path.

## Compatibility and Migration

- Backward-compatible additive response change.
- No DB migration required.
- No breaking API version bump required.

## Open Risks

1. Cached FX in session is per user session, not shared globally.
2. If app reloads and backend FX is down from start, converter remains unavailable until a valid rate appears.

## Acceptance Criteria

1. Dashboard API returns both total currencies (`total_portfolio_mxn`, `total_portfolio_usd`) when FX is available.
2. Streamlit shows a working USD/MXN converter.
3. Converter keeps working with last cached rate when live FX temporarily fails.
4. UI clearly indicates rate source and fallback state.
