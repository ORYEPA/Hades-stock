import os
from difflib import SequenceMatcher

import httpx
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from app.fx_converter import convert_amount, resolve_effective_rate

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
TIMEOUT = 20
PIE_COLOR_RANGE = [
    "#60A5FA",
    "#3B82F6",
    "#2563EB",
    "#1D4ED8",
    "#38BDF8",
    "#22D3EE",
    "#06B6D4",
    "#0891B2",
    "#7DD3FC",
    "#0EA5E9",
]


def apply_theme() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
        :root {
            --surface-0: #0b1220;
            --surface-1: #10192b;
            --surface-2: #15223a;
            --surface-3: #1b2c47;
            --ink-strong: #e6edf8;
            --ink-mid: #b3c1d6;
            --ink-soft: #8999b0;
            --line-soft: rgba(147, 170, 201, 0.22);
            --line-strong: rgba(96, 165, 250, 0.48);
            --accent: #60a5fa;
            --accent-soft: rgba(96, 165, 250, 0.2);
            --success: #34d399;
            --warning: #fbbf24;
            --danger: #f87171;
        }
        .stApp {
            background:
                radial-gradient(circle at 12% 8%, rgba(96, 165, 250, 0.16), transparent 28%),
                radial-gradient(circle at 88% 12%, rgba(56, 189, 248, 0.12), transparent 28%),
                linear-gradient(180deg, #0b1220 0%, #0d1627 55%, #0b1220 100%);
            color: var(--ink-strong);
        }
        html, body, [class*="css"] {
            font-family: "IBM Plex Sans", "Trebuchet MS", sans-serif;
            color: var(--ink-strong);
        }
        h1, h2, h3 {
            font-family: "Sora", "Avenir Next", sans-serif;
            letter-spacing: -0.015em;
            color: var(--ink-strong);
        }
        p, label, span, div {
            color: var(--ink-mid);
        }
        .block-container {
            max-width: 1280px;
            padding-top: 1.2rem;
            padding-bottom: 2.4rem;
        }
        .hero-banner {
            background: linear-gradient(128deg, rgba(23, 37, 61, 0.88), rgba(13, 24, 42, 0.96));
            border: 1px solid var(--line-strong);
            border-radius: 16px;
            padding: 1.15rem 1.25rem 1rem 1.25rem;
            margin-bottom: 0.8rem;
            box-shadow: 0 10px 24px rgba(3, 7, 14, 0.35);
        }
        .hero-banner .kicker {
            margin: 0;
            font-size: 0.78rem;
            text-transform: uppercase;
            letter-spacing: 0.12em;
            font-weight: 600;
            color: var(--ink-soft);
        }
        .hero-banner .headline {
            margin: 0.2rem 0 0.3rem 0;
            font-size: 1.7rem;
            font-weight: 700;
            line-height: 1.2;
            color: var(--ink-strong);
        }
        .hero-banner .subline {
            margin: 0;
            color: var(--ink-mid);
            font-size: 0.96rem;
        }
        div[data-testid="stMetric"] {
            background: var(--surface-2);
            border: 1px solid var(--line-soft);
            border-radius: 14px;
            padding: 0.8rem 0.9rem;
            box-shadow: 0 8px 18px rgba(2, 6, 14, 0.26);
            min-height: 118px;
            height: 100%;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        div[data-testid="stMetricLabel"] {
            min-height: 1.9rem;
        }
        div[data-testid="stMetricLabel"] p {
            text-transform: none;
            letter-spacing: 0.03em;
            color: var(--ink-soft);
            font-size: 0.74rem;
            font-weight: 600;
            line-height: 1.2;
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
        }
        div[data-testid="stMetricValue"] {
            font-family: "Sora", "Avenir Next", sans-serif;
            color: var(--ink-strong);
            font-size: 1.18rem;
            line-height: 1.2;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.35rem;
        }
        .stTabs [data-baseweb="tab"] {
            background: var(--surface-1);
            border: 1px solid var(--line-soft);
            border-radius: 999px;
            color: var(--ink-mid);
            padding: 0.34rem 0.95rem;
            font-weight: 600;
        }
        .stTabs [data-baseweb="tab"]:hover {
            border-color: var(--line-strong);
            color: var(--ink-strong);
        }
        .stTabs [aria-selected="true"] {
            background: var(--accent-soft) !important;
            color: var(--ink-strong) !important;
            border-color: var(--line-strong) !important;
        }
        .stButton > button {
            border-radius: 10px;
            border: 1px solid var(--line-soft);
            background: var(--surface-2);
            color: var(--ink-strong);
            font-weight: 600;
        }
        .stButton > button:hover {
            border-color: var(--line-strong);
            color: var(--accent);
            background: var(--surface-3);
        }
        .stButton > button:focus {
            box-shadow: 0 0 0 0.2rem rgba(96, 165, 250, 0.24);
        }
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div {
            background: var(--surface-1);
            border-color: var(--line-soft);
        }
        div[data-baseweb="input"] input,
        div[data-baseweb="select"] input,
        div[data-baseweb="select"] span {
            color: var(--ink-strong) !important;
        }
        div[data-baseweb="radio"] label,
        div[data-testid="stCheckbox"] label,
        div[data-testid="stCheckbox"] p {
            color: var(--ink-mid) !important;
        }
        div[data-testid="stAlert"] {
            border: 1px solid var(--line-soft);
            border-radius: 10px;
            background: var(--surface-2);
        }
        [data-testid="stCaptionContainer"] p {
            color: var(--ink-soft) !important;
        }
        div[data-testid="stDataFrame"] {
            border: 1px solid var(--line-soft);
            border-radius: 12px;
            overflow: hidden;
            background: var(--surface-1);
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def compact_top_slices(
    data: pd.DataFrame, label_col: str, value_col: str, max_slices: int = 9
) -> pd.DataFrame:
    ordered = data.sort_values(value_col, ascending=False).reset_index(drop=True)
    if len(ordered) <= max_slices:
        return ordered

    head = ordered.iloc[: max_slices - 1].copy()
    remainder = ordered.iloc[max_slices - 1 :][value_col].sum()
    other = pd.DataFrame([{label_col: "OTROS", value_col: remainder}])
    return pd.concat([head, other], ignore_index=True)


def render_donut_chart(
    data: pd.DataFrame, label_col: str, value_col: str, title: str, value_title: str
) -> None:
    if data.empty:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    chart_data = data[[label_col, value_col]].copy()
    chart_data[value_col] = pd.to_numeric(chart_data[value_col], errors="coerce")
    chart_data = chart_data.dropna(subset=[value_col])
    chart_data = chart_data[chart_data[value_col] > 0]
    chart_data = compact_top_slices(chart_data, label_col, value_col)
    if chart_data.empty:
        st.caption("No hay datos positivos para esta grafica.")
        return

    st.markdown(f"##### {title}")
    st.vega_lite_chart(
        chart_data,
        {
            "mark": {
                "type": "arc",
                "innerRadius": 68,
                "cornerRadius": 4,
                "stroke": "rgba(164, 183, 211, 0.24)",
                "strokeWidth": 1.2,
            },
            "encoding": {
                "theta": {"field": value_col, "type": "quantitative"},
                "color": {
                    "field": label_col,
                    "type": "nominal",
                    "scale": {"range": PIE_COLOR_RANGE},
                    "legend": {"title": "", "labelLimit": 160, "labelColor": "#b3c1d6"},
                },
                "tooltip": [
                    {"field": label_col, "type": "nominal", "title": "Etiqueta"},
                    {
                        "field": value_col,
                        "type": "quantitative",
                        "title": value_title,
                        "format": ",.2f",
                    },
                ],
                "order": {"field": value_col, "type": "quantitative", "sort": "descending"},
            },
            "view": {"stroke": None, "fill": "transparent"},
            "config": {
                "background": "transparent",
                "legend": {
                    "titleColor": "#8999b0",
                    "labelColor": "#b3c1d6",
                    "symbolType": "circle",
                },
            },
            "height": 320,
        },
        use_container_width=True,
    )


def api_get(path: str) -> dict | list:
    response = httpx.get(f"{API_BASE_URL}{path}", timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def api_post(path: str, payload: dict | None = None) -> dict:
    response = httpx.post(f"{API_BASE_URL}{path}", json=payload, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def load_dashboard() -> dict:
    return api_get("/dashboard")


def load_holdings() -> list[dict]:
    return api_get("/holdings")


def load_performance(days: int) -> dict:
    return api_get(f"/performance?days={days}")


def load_dividend_calendar(days_ahead: int) -> dict:
    return api_get(f"/dividends/calendar?days_ahead={days_ahead}")


def load_history(symbol: str, days: int) -> dict:
    return api_get(f"/history/{symbol}?days={days}")

def load_symbol_search(query: str) -> list[dict]:
    data = api_get(f"/symbols/search?q={query}")
    return data.get("results", [])


def load_insights(symbol: str, news_days: int) -> dict:
    return api_get(f"/insights/{symbol}?news_days={news_days}")


def format_symbol_option(option: dict) -> str:
    symbol = option.get("symbol", "")
    description = option.get("description", "")
    type_label = option.get("type", "")
    if description and type_label:
        return f"{symbol} - {description} ({type_label})"
    if description:
        return f"{symbol} - {description}"
    return symbol


def _similarity_score(query: str, option: dict) -> float:
    q = query.upper().strip()
    symbol = (option.get("symbol") or "").upper()
    description = (option.get("description") or "").upper()
    if not q:
        return 0.0
    if symbol == q:
        return 1000.0
    if symbol.startswith(q):
        return 900.0 - (len(symbol) - len(q))
    if q in symbol:
        return 800.0 - symbol.index(q)
    symbol_ratio = SequenceMatcher(None, q, symbol).ratio()
    desc_ratio = SequenceMatcher(None, q, description).ratio()
    return max(symbol_ratio, desc_ratio * 0.85)


def rank_suggestions(query: str, suggestions: list[dict]) -> list[dict]:
    return sorted(
        suggestions,
        key=lambda item: _similarity_score(query, item),
        reverse=True,
    )


def render_holding_form(form_key: str, currency: str) -> None:
    symbol_key = f"{form_key}_symbol"
    suggest_key = f"{form_key}_suggestions"
    titles_key = f"{form_key}_titles"
    avg_cost_key = f"{form_key}_avg_cost"
    invested_key = f"{form_key}_invested"
    save_key = f"{form_key}_save"

    symbol_input = st.text_input(
        "Ticker",
        placeholder="AAPL",
        key=symbol_key,
    ).strip().upper()
    suggestions = []
    suggestions_error = None
    if symbol_input:
        query_variants = [symbol_input]
        if currency == "MXN":
            if not symbol_input.endswith(".MX"):
                query_variants.append(f"{symbol_input}.MX")
            if ":MX" not in symbol_input:
                query_variants.append(f"{symbol_input}:MX")

        merged: list[dict] = []
        seen_symbols: set[str] = set()
        had_error = False
        for query in query_variants:
            try:
                found = load_symbol_search(query)
            except httpx.HTTPError:
                had_error = True
                continue
            for item in found:
                symbol = (item.get("symbol") or "").upper()
                if symbol and symbol not in seen_symbols:
                    seen_symbols.add(symbol)
                    merged.append(item)

        suggestions = rank_suggestions(symbol_input, merged)
        if not suggestions and had_error:
            suggestions_error = "symbol search unavailable"
        if not suggestions and currency == "MXN":
            fallback_symbols = [f"{symbol_input}.MX", symbol_input]
            if symbol_input.endswith(".MX"):
                fallback_symbols = [symbol_input]
            suggestions = [
                {
                    "symbol": candidate,
                    "description": "Sugerencia MX",
                    "type": "manual",
                }
                for candidate in fallback_symbols
            ]

    effective_symbol = symbol_input
    if suggestions:
        options = [format_symbol_option(item) for item in suggestions]
        selected = st.selectbox("Suggestions", options, index=0, key=suggest_key)
        selected_symbol = selected.split(" - ", 1)[0].strip()
        if selected_symbol:
            effective_symbol = selected_symbol
    elif symbol_input and suggestions_error is None:
        st.caption("No matching symbols found.")
    elif suggestions_error:
        st.caption("Symbol suggestions unavailable right now.")

    titles = st.number_input(
        "Numero de titulos",
        min_value=0.0,
        step=1.0,
        value=0.0,
        key=titles_key,
    )
    avg_cost = st.number_input(
        f"Avg Cost ({currency})",
        min_value=0.0,
        step=0.01,
        value=0.0,
        key=avg_cost_key,
    )
    estimated_invested = float(titles * avg_cost)
    invested_amount = st.number_input(
        f"Cantidad invertida ({currency})",
        min_value=0.0,
        step=0.01,
        value=estimated_invested,
        key=invested_key,
        help="Si no aplica o no la conoces, dejala en 0 y se calcula con titulos x costo promedio.",
    )
    submitted = st.button(f"Save {currency}", key=save_key)

    if submitted:
        symbol = effective_symbol.strip().upper()
        if not symbol:
            st.error("Ticker is required.")
        else:
            try:
                saved = api_post(
                    "/holdings",
                    {
                        "symbol": symbol,
                        "currency": currency,
                        "shares": titles,
                        "avg_cost": avg_cost,
                        "invested_amount": invested_amount,
                    },
                )
                st.success(f"Saved {saved['symbol']} ({saved['currency']}) successfully.")
            except httpx.HTTPError as exc:
                st.error(f"Failed to save holding: {exc}")


st.set_page_config(page_title="Stocks Follow Dashboard", page_icon=":chart_with_upwards_trend:", layout="wide")
apply_theme()
st.markdown(
    """
    <div class="hero-banner">
        <p class="kicker">HADES STOCKS</p>
        <p class="headline">Portfolio Control Room</p>
        <p class="subline">Monitorea simbolos, refresca precios y revisa contexto de mercado desde una sola vista.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption(f"Backend API: {API_BASE_URL}")

try:
    dashboard = load_dashboard()
    holdings = load_holdings()
except httpx.HTTPError as exc:
    st.error(f"Could not connect to API: {exc}")
    st.stop()

totals = dashboard.get("totals", {})
positions = dashboard.get("positions", [])

if "last_usd_mxn_rate" not in st.session_state:
    st.session_state["last_usd_mxn_rate"] = None
if "last_usd_mxn_asof" not in st.session_state:
    st.session_state["last_usd_mxn_asof"] = None

live_rate_raw = totals.get("usd_mxn_rate")
try:
    live_rate_candidate = float(live_rate_raw)
except (TypeError, ValueError):
    live_rate_candidate = None
live_rate = live_rate_candidate if live_rate_candidate is not None and live_rate_candidate > 0 else None
if live_rate is not None:
    st.session_state["last_usd_mxn_rate"] = live_rate
    st.session_state["last_usd_mxn_asof"] = dashboard.get("asof")

cached_rate_raw = st.session_state.get("last_usd_mxn_rate")
try:
    cached_rate_candidate = float(cached_rate_raw)
except (TypeError, ValueError):
    cached_rate_candidate = None
cached_rate = cached_rate_candidate if cached_rate_candidate is not None and cached_rate_candidate > 0 else None

effective_rate, fx_source = resolve_effective_rate(
    live_rate=live_rate,
    cached_rate=cached_rate,
)

top_left, top_right = st.columns([2.2, 1], gap="large")
with top_left:
    st.subheader("Agregar / Actualizar posiciones")
    usd_tab, mxn_tab = st.tabs(["USD", "MXN"])
    with usd_tab:
        render_holding_form("holding_form_usd", "USD")
    with mxn_tab:
        render_holding_form("holding_form_mxn", "MXN")

with top_right:
    st.subheader("Acciones rapidas")
    if st.button("Refrescar precios ahora", type="primary", use_container_width=True):
        try:
            refresh_result = api_post("/refresh")
            updated = refresh_result.get("updated", [])
            errors = refresh_result.get("errors", [])
            updated_count = len(updated)
            error_count = len(errors)
            if error_count:
                st.warning(
                    f"Refresh completado con {error_count} errores. Se actualizaron {updated_count} posiciones."
                )
                preview = " | ".join(
                    f"{item.get('symbol', '?')}: {item.get('error', 'unknown error')}"
                    for item in errors[:3]
                )
                if preview:
                    st.caption(preview)
            else:
                st.success(f"Refresh completado. Se actualizaron {updated_count} posiciones.")
        except httpx.HTTPError as exc:
            st.error(f"Failed to refresh prices: {exc}")

    st.divider()
    st.subheader("Eliminar posicion")
    delete_symbol = st.text_input("Ticker a eliminar", placeholder="AAPL").strip().upper()
    confirm_delete = st.checkbox("Confirmo que se borrara la posicion y snapshots.")
    if st.button("Eliminar", type="secondary", use_container_width=True):
        if not delete_symbol:
            st.error("Ticker is required.")
        elif not confirm_delete:
            st.warning("Please confirm deletion.")
        else:
            try:
                result = httpx.delete(f"{API_BASE_URL}/holdings/{delete_symbol}", timeout=TIMEOUT)
                result.raise_for_status()
                data = result.json()
                st.success(
                    f"Deleted {data['symbol']} | price snapshots: {data['deleted_snapshots']} | value snapshots: {data.get('deleted_value_snapshots', 0)}."
                )
            except httpx.HTTPError as exc:
                st.error(f"Failed to delete holding: {exc}")

usd_value = float(totals.get("value_usd", 0) or 0)
usd_value_in_mxn = totals.get("value_usd_in_mxn")
if usd_value_in_mxn is None:
    usd_value_in_mxn = convert_amount(usd_value, "USD_TO_MXN", effective_rate)
gain_loss_total = totals.get("gain_loss", 0.0)
gain_loss_pct = totals.get("gain_loss_pct")
total_mxn = totals.get("total_portfolio_mxn")
total_usd = totals.get("total_portfolio_usd")
kpi_items = [
    ("As Of", dashboard.get("asof", "-"), None),
    ("USD Value", f"${usd_value:,.2f}", None),
    ("USD -> MXN", f"${usd_value_in_mxn:,.2f}" if usd_value_in_mxn is not None else "N/A", None),
    ("Total Invertido", f"${totals.get('invested_amount', 0):,.2f}", None),
    (
        "Ganancia / Perdida",
        f"${gain_loss_total:,.2f}",
        (f"{gain_loss_pct:,.2f}%" if gain_loss_pct is not None else None),
    ),
    ("Total MXN", f"${total_mxn:,.2f}" if total_mxn is not None else "N/A", None),
    ("Total USD", f"${total_usd:,.2f}" if total_usd is not None else "N/A", None),
]
for row_start in range(0, len(kpi_items), 4):
    row_columns = st.columns(4, gap="small")
    for offset in range(4):
        item_idx = row_start + offset
        if item_idx >= len(kpi_items):
            continue
        label, value, delta = kpi_items[item_idx]
        with row_columns[offset]:
            st.metric(label, value, delta=delta)
if fx_source == "live" and effective_rate is not None:
    st.caption(f"FX: live | USD/MXN {effective_rate:,.4f}")
elif fx_source == "cached" and effective_rate is not None:
    last_fx_asof = st.session_state.get("last_usd_mxn_asof") or "unknown date"
    st.warning(
        f"FX live no disponible, usando ultima tasa guardada ({effective_rate:,.4f}) del {last_fx_asof}."
    )
else:
    st.error("FX rate unavailable. Conversion disabled until a valid USD/MXN rate is available.")
if totals.get("fx_error"):
    st.warning(f"FX conversion unavailable: {totals['fx_error']}")

st.subheader("Conversor USD/MXN")
converter_left, converter_mid, converter_right = st.columns([1.3, 1, 1.2], gap="large")
with converter_left:
    direction_label = st.radio(
        "Direccion",
        ["USD -> MXN", "MXN -> USD"],
        horizontal=True,
        key="fx_converter_direction",
    )
with converter_mid:
    amount_to_convert = st.number_input(
        "Monto",
        min_value=0.0,
        value=100.0,
        step=1.0,
        key="fx_converter_amount",
    )
with converter_right:
    conversion_direction = "USD_TO_MXN" if direction_label == "USD -> MXN" else "MXN_TO_USD"
    converted_amount = convert_amount(amount_to_convert, conversion_direction, effective_rate)
    if converted_amount is None:
        st.metric("Resultado", "N/A")
        st.caption("Sin tasa USD/MXN disponible.")
    elif conversion_direction == "USD_TO_MXN":
        st.metric("Resultado (MXN)", f"${converted_amount:,.2f} MXN")
    else:
        st.metric("Resultado (USD)", f"${converted_amount:,.2f}")

portfolio_tab, history_tab, insights_tab, dividends_tab, raw_tab = st.tabs(
    ["Portafolio", "Historico", "Insights", "Dividendos", "Datos"]
)

with portfolio_tab:
    st.subheader("Posiciones")
    if positions:
        positions_df = pd.DataFrame(positions)
        st.dataframe(
            positions_df,
            use_container_width=True,
            column_config={
                "currency": st.column_config.TextColumn("Currency"),
                "titles": st.column_config.NumberColumn("Titulos", format="%.4f"),
                "avg_cost": st.column_config.NumberColumn("Avg Cost (native)", format="%.2f"),
                "invested_amount": st.column_config.NumberColumn("Invertido (native)", format="%.2f"),
                "price_today": st.column_config.NumberColumn("Price Today (native)", format="%.2f"),
                "value": st.column_config.NumberColumn("Value (native)", format="%.2f"),
                "value_mxn_equiv": st.column_config.NumberColumn("Value in MXN", format="$%.2f"),
                "gain_loss": st.column_config.NumberColumn("Ganancia/Perdida (native)", format="%.2f"),
                "gain_loss_pct": st.column_config.NumberColumn("Ganancia %", format="%.2f%%"),
                "daily_pl": st.column_config.NumberColumn("Daily P/L (native)", format="%.2f"),
            },
        )

        st.markdown("#### Evolucion diaria de la inversion")
        perf_choice = st.radio(
            "Ventana",
            ["30D", "90D", "180D"],
            horizontal=True,
            key="performance_window",
        )
        perf_days = {"30D": 30, "90D": 90, "180D": 180}[perf_choice]
        try:
            performance = load_performance(perf_days)
            timeline = performance.get("timeline", [])
            if timeline:
                perf_df = pd.DataFrame(timeline)
                perf_df["asof"] = pd.to_datetime(perf_df["asof"])
                perf_df = perf_df.set_index("asof")
                perf_cols = st.columns(2, gap="large")
                with perf_cols[0]:
                    st.caption("Valor total")
                    st.line_chart(perf_df[["market_value", "invested_amount"]])
                with perf_cols[1]:
                    st.caption("Ganancia / Perdida acumulada")
                    st.line_chart(perf_df["gain_loss"])
            else:
                st.caption("No hay historico diario todavia. Ejecuta refresh para guardar snapshots.")
        except httpx.HTTPError as exc:
            st.caption(f"Performance no disponible: {exc}")

        pie_left, pie_right = st.columns(2, gap="large")
        with pie_left:
            if positions_df["value_mxn_equiv"].notna().all():
                symbol_distribution = (
                    positions_df.groupby("symbol", as_index=False)["value_mxn_equiv"]
                    .sum()
                    .rename(columns={"value_mxn_equiv": "value_mxn"})
                )
                render_donut_chart(
                    symbol_distribution,
                    "symbol",
                    "value_mxn",
                    "Distribucion por simbolo (MXN equivalente)",
                    "Valor MXN",
                )
            else:
                st.caption(
                    "Sin conversion completa a MXN. Se muestran dos pasteles por moneda nativa."
                )
                usd_distribution = (
                    positions_df[positions_df["currency"] == "USD"]
                    .groupby("symbol", as_index=False)["value"]
                    .sum()
                    .rename(columns={"value": "value_usd"})
                )
                mxn_distribution = (
                    positions_df[positions_df["currency"] == "MXN"]
                    .groupby("symbol", as_index=False)["value"]
                    .sum()
                    .rename(columns={"value": "value_mxn"})
                )
                if not usd_distribution.empty:
                    render_donut_chart(
                        usd_distribution,
                        "symbol",
                        "value_usd",
                        "Distribucion por simbolo (USD)",
                        "Valor USD",
                    )
                if not mxn_distribution.empty:
                    render_donut_chart(
                        mxn_distribution,
                        "symbol",
                        "value_mxn",
                        "Distribucion por simbolo (MXN)",
                        "Valor MXN",
                    )

        with pie_right:
            if totals.get("value_usd_in_mxn") is not None:
                mix_distribution = pd.DataFrame(
                    [
                        {"bucket": "USD -> MXN", "value_mxn": totals.get("value_usd_in_mxn") or 0.0},
                        {"bucket": "MXN", "value_mxn": totals.get("value_mxn") or 0.0},
                    ]
                )
                render_donut_chart(
                    mix_distribution,
                    "bucket",
                    "value_mxn",
                    "Composicion por moneda (MXN equivalente)",
                    "Valor MXN",
                )
            else:
                currency_counts = (
                    positions_df.groupby("currency", as_index=False)
                    .size()
                    .rename(columns={"size": "symbols"})
                )
                render_donut_chart(
                    currency_counts,
                    "currency",
                    "symbols",
                    "Cantidad de simbolos por moneda",
                    "Simbolos",
                )
                st.caption("Activa el tipo de cambio USD/MXN para ver composicion por valor.")

        if positions_df["value_mxn_equiv"].notna().any():
            chart_df = (
                positions_df[["symbol", "value_mxn_equiv"]]
                .groupby("symbol", as_index=False)
                .sum()
                .sort_values("value_mxn_equiv", ascending=False)
                .set_index("symbol")
            )
            st.subheader("Top simbolos por valor (MXN)")
            st.bar_chart(chart_df)
        else:
            native_chart_df = (
                positions_df.assign(symbol_currency=positions_df["symbol"] + " (" + positions_df["currency"] + ")")[
                    ["symbol_currency", "value"]
                ]
                .sort_values("value", ascending=False)
                .set_index("symbol_currency")
            )
            st.subheader("Top simbolos por valor nativo")
            st.bar_chart(native_chart_df)
    else:
        st.info("No positions found. Add one from the form above.")

with history_tab:
    st.subheader("Historico de mercado")
    with st.form("history_form"):
        history_symbol_input = st.text_input("Symbol", value="AAPL", key="history_symbol").strip().upper()
        history_suggestions = []
        if history_symbol_input:
            try:
                history_suggestions = load_symbol_search(history_symbol_input)
            except httpx.HTTPError:
                history_suggestions = []
        if history_suggestions:
            history_options = [format_symbol_option(item) for item in history_suggestions]
            history_selected = st.selectbox("Suggestions", history_options, index=0, key="history_suggest")
            history_selected_symbol = history_selected.split(" - ", 1)[0].strip()
            if history_selected_symbol and history_selected_symbol != history_symbol_input:
                st.session_state["history_symbol"] = history_selected_symbol
                history_symbol_input = history_selected_symbol
        history_range = st.radio("Range", ["1M", "1Y"], horizontal=True)
        history_submit = st.form_submit_button("Load History")

    if history_submit:
        history_symbol = st.session_state.get("history_symbol", "").strip().upper()
        if not history_symbol:
            st.error("Symbol is required.")
        else:
            history_days = 30 if history_range == "1M" else 365
            try:
                history = load_history(history_symbol, history_days)
                points = history.get("points", [])
                if points:
                    history_df = pd.DataFrame(points)
                    history_df["asof"] = pd.to_datetime(history_df["asof"])
                    history_df = history_df.set_index("asof")
                    st.line_chart(history_df["price"])
                else:
                    st.caption("No data returned for this symbol/range.")
            except httpx.HTTPError as exc:
                st.error(f"Failed to load history: {exc}")
    else:
        st.caption("Example: use AAPL for stock or XAUUSD for gold.")

with insights_tab:
    st.subheader("Stock insights")
    with st.form("insights_form"):
        insights_symbol_input = st.text_input("Symbol", value="AAPL", key="insights_symbol").strip().upper()
        insights_suggestions = []
        if insights_symbol_input:
            try:
                insights_suggestions = load_symbol_search(insights_symbol_input)
            except httpx.HTTPError:
                insights_suggestions = []
        if insights_suggestions:
            insights_options = [format_symbol_option(item) for item in insights_suggestions]
            insights_selected = st.selectbox(
                "Suggestions", insights_options, index=0, key="insights_suggest"
            )
            insights_selected_symbol = insights_selected.split(" - ", 1)[0].strip()
            if insights_selected_symbol and insights_selected_symbol != insights_symbol_input:
                st.session_state["insights_symbol"] = insights_selected_symbol
                insights_symbol_input = insights_selected_symbol

        news_range = st.radio("News Range", ["7D", "30D"], horizontal=True, key="insights_news")
        insights_submit = st.form_submit_button("Load Insights")

    if insights_submit:
        insights_symbol = st.session_state.get("insights_symbol", "").strip().upper()
        if not insights_symbol:
            st.error("Symbol is required.")
        else:
            insights_news_days = 7 if news_range == "7D" else 30
            try:
                insights = load_insights(insights_symbol, insights_news_days)
                profile = insights.get("profile", {})
                errors = insights.get("errors", [])
                if errors:
                    st.warning("Some data could not be loaded:")
                    for item in errors:
                        st.write(f"- {item}")
                st.caption(insights.get("summary", ""))

                info_cols = st.columns(4)
                info_cols[0].metric("Industry", profile.get("industry", "-"))
                info_cols[1].metric("Exchange", profile.get("exchange", "-"))
                info_cols[2].metric("Market Cap", f"${profile.get('market_cap', 0):,.2f}")
                info_cols[3].metric("Shares Outstanding", f"{profile.get('share_outstanding', 0):,.2f}")

                news_items = insights.get("news", [])
                st.subheader("Latest News")
                if news_items:
                    for idx, item in enumerate(news_items):
                        headline = item.get("headline") or "Untitled"
                        source = item.get("source") or "Unknown source"
                        st.write(f"{headline} ({source})")
                        if item.get("url"):
                            st.link_button("Open", item["url"], key=f"news_open_{idx}")
                else:
                    st.caption("No news available for this period.")
            except httpx.HTTPError as exc:
                st.error(f"Failed to load insights: {exc}")

with dividends_tab:
    st.subheader("Calendario de dividendos")
    horizon_choice = st.radio(
        "Horizonte",
        ["3M", "6M", "12M"],
        horizontal=True,
        key="dividend_horizon",
    )
    days_ahead = {"3M": 90, "6M": 180, "12M": 365}[horizon_choice]
    try:
        dividend_payload = load_dividend_calendar(days_ahead)
        dividend_events = dividend_payload.get("events", [])
        dividend_errors = dividend_payload.get("errors", [])
        total_estimated = float(dividend_payload.get("total_estimated_amount", 0.0) or 0.0)

        metric_left, metric_right = st.columns(2)
        metric_left.metric("Dividendos estimados", f"${total_estimated:,.2f}")
        metric_right.metric("Eventos", f"{len(dividend_events)}")

        if dividend_errors:
            st.warning("No se pudo obtener dividendos para algunos simbolos.")
            st.caption(
                " | ".join(
                    f"{item.get('symbol', '?')}: {item.get('error', 'unknown error')}"
                    for item in dividend_errors[:3]
                )
            )

        if dividend_events:
            dividends_df = pd.DataFrame(dividend_events)

            estimated_valid = dividends_df.dropna(subset=["estimated_amount"])
            if not estimated_valid.empty:
                by_symbol = (
                    estimated_valid.groupby("symbol", as_index=False)["estimated_amount"]
                    .sum()
                    .sort_values("estimated_amount", ascending=False)
                )
                render_donut_chart(
                    by_symbol,
                    "symbol",
                    "estimated_amount",
                    "Estimado por simbolo",
                    "Dividendos estimados",
                )

            date_source = dividends_df["payment_date"]
            if date_source.isna().all():
                date_source = dividends_df["ex_date"]
            if date_source.isna().all():
                date_source = dividends_df["date"]
            monthly_df = dividends_df.copy()
            monthly_df["event_date"] = pd.to_datetime(date_source, errors="coerce")
            monthly_df = monthly_df.dropna(subset=["event_date", "estimated_amount"])
            if not monthly_df.empty:
                monthly_df["month"] = monthly_df["event_date"].dt.to_period("M").astype(str)
                monthly_rollup = monthly_df.groupby("month", as_index=False)["estimated_amount"].sum()
                monthly_rollup = monthly_rollup.set_index("month")
                st.caption("Proyeccion mensual estimada")
                st.bar_chart(monthly_rollup)

            st.dataframe(
                dividends_df,
                use_container_width=True,
                column_config={
                    "symbol": st.column_config.TextColumn("Symbol"),
                    "currency": st.column_config.TextColumn("Currency"),
                    "titles": st.column_config.NumberColumn("Titulos", format="%.4f"),
                    "cash_amount": st.column_config.NumberColumn("Dividendo por titulo", format="%.4f"),
                    "estimated_amount": st.column_config.NumberColumn(
                        "Monto estimado", format="%.2f"
                    ),
                    "declaration_date": st.column_config.DateColumn("Declaracion"),
                    "ex_date": st.column_config.DateColumn("Ex-Dividendo"),
                    "record_date": st.column_config.DateColumn("Record Date"),
                    "payment_date": st.column_config.DateColumn("Pago"),
                },
            )
        else:
            st.caption("No hay eventos de dividendos en el horizonte seleccionado.")
    except httpx.HTTPError as exc:
        st.error(f"No se pudo cargar el calendario de dividendos: {exc}")

with raw_tab:
    st.subheader("Raw holdings")
    if holdings:
        holdings_df = pd.DataFrame(holdings)
        st.dataframe(
            holdings_df,
            use_container_width=True,
            column_config={
                "currency": st.column_config.TextColumn("Currency"),
                "shares": st.column_config.NumberColumn("Shares", format="%.4f"),
                "avg_cost": st.column_config.NumberColumn("Avg Cost (native)", format="%.2f"),
                "invested_amount": st.column_config.NumberColumn(
                    "Invertido (native)", format="%.2f"
                ),
            },
        )
    else:
        st.caption("No holdings in database yet.")
