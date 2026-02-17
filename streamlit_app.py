import os
from datetime import date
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
    "#A55032",
    "#B86343",
    "#CC9C71",
    "#DAB58E",
    "#64664C",
    "#7A7C63",
    "#8E9077",
    "#F2E7D6",
    "#9A7D60",
    "#3A3B31",
]
CHART_COLOR_CHESTNUT = "#A55032"
CHART_COLOR_BUFF = "#CC9C71"
CHART_COLOR_EBONY = "#64664C"
CHART_COLOR_ANTIQUE = "#F2E7D6"
CHART_GRID_SOFT = "rgba(204, 156, 113, 0.18)"
TABLE_BG = "#262721"
TABLE_BG_HEADER = "#303129"
TABLE_BORDER = "rgba(204, 156, 113, 0.24)"


def apply_theme() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Sora:wght@400;600;700&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
        :root {
            --surface-0: #1C1D18;
            --surface-1: #262721;
            --surface-2: #303129;
            --surface-3: #3B3D33;
            --ink-strong: #F2E7D6;
            --ink-mid: #CC9C71;
            --ink-soft: #A68A6E;
            --line-soft: rgba(204, 156, 113, 0.22);
            --line-strong: rgba(165, 80, 50, 0.5);
            --accent: #A55032;
            --accent-soft: rgba(165, 80, 50, 0.2);
            --success: #64664C;
            --warning: #CC9C71;
            --danger: #A55032;
        }
        .stApp {
            background:
                radial-gradient(circle at 12% 8%, rgba(165, 80, 50, 0.22), transparent 30%),
                radial-gradient(circle at 88% 12%, rgba(204, 156, 113, 0.14), transparent 28%),
                linear-gradient(180deg, #1C1D18 0%, #21221C 55%, #1C1D18 100%);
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
            background: linear-gradient(128deg, rgba(165, 80, 50, 0.34), rgba(100, 102, 76, 0.34));
            border: 1px solid var(--line-strong);
            border-radius: 16px;
            padding: 1.15rem 1.25rem 1rem 1.25rem;
            margin-bottom: 0.8rem;
            box-shadow: 0 10px 24px rgba(6, 7, 6, 0.34);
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
            box-shadow: 0 8px 18px rgba(6, 7, 6, 0.3);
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
            box-shadow: 0 0 0 0.2rem rgba(165, 80, 50, 0.28);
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
            --gdg-bg-cell: var(--surface-1);
            --gdg-bg-cell-medium: var(--surface-2);
            --gdg-bg-header: var(--surface-2);
            --gdg-bg-header-hovered: var(--surface-3);
            --gdg-bg-header-has-focus: var(--surface-3);
            --gdg-bg-search-result: rgba(165, 80, 50, 0.22);
            --gdg-bg-search-result-has-focus: rgba(165, 80, 50, 0.32);
            --gdg-fg-cell: var(--ink-strong);
            --gdg-fg-header: var(--ink-mid);
            --gdg-fg-icon-header: var(--ink-soft);
            --gdg-bg-icon-header: var(--accent-soft);
            --gdg-border-color: rgba(204, 156, 113, 0.24);
            --gdg-horizontal-border-color: rgba(204, 156, 113, 0.2);
            --gdg-accent-color: var(--accent);
            --gdg-accent-fg: var(--ink-strong);
            --gdg-text-dark: var(--ink-strong);
            --gdg-text-medium: var(--ink-mid);
            --gdg-text-light: var(--ink-soft);
            --gdg-text-bubble: var(--ink-strong);
            --gdg-link-color: var(--ink-strong);
            --gdg-font-family: "IBM Plex Sans", "Trebuchet MS", sans-serif;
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
                "stroke": "rgba(204, 156, 113, 0.26)",
                "strokeWidth": 1.2,
            },
            "encoding": {
                "theta": {"field": value_col, "type": "quantitative"},
                "color": {
                    "field": label_col,
                    "type": "nominal",
                    "scale": {"range": PIE_COLOR_RANGE},
                    "legend": {"title": "", "labelLimit": 160, "labelColor": "#CC9C71"},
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
                    "titleColor": "#A68A6E",
                    "labelColor": "#CC9C71",
                    "symbolType": "circle",
                },
            },
            "height": 320,
        },
        use_container_width=True,
    )


def _chart_axis_config() -> dict:
    return {
        "labelColor": CHART_COLOR_BUFF,
        "titleColor": CHART_COLOR_BUFF,
        "domainColor": CHART_GRID_SOFT,
        "gridColor": CHART_GRID_SOFT,
        "tickColor": CHART_GRID_SOFT,
        "labelFontSize": 12,
    }


def render_line_series_chart(
    data: pd.DataFrame,
    x_col: str,
    y_cols: list[str],
    colors: list[str],
    *,
    labels: dict[str, str] | None = None,
    x_type: str = "temporal",
) -> None:
    if data.empty:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    working = data.copy()
    if x_col not in working.columns:
        working = working.reset_index()
    if x_col not in working.columns:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    for col in y_cols:
        working[col] = pd.to_numeric(working[col], errors="coerce")

    chart_data = working[[x_col, *y_cols]].melt(
        id_vars=[x_col], value_vars=y_cols, var_name="series", value_name="value"
    )
    chart_data = chart_data.dropna(subset=["value"])
    if chart_data.empty:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    if labels:
        chart_data["series_label"] = chart_data["series"].map(labels).fillna(chart_data["series"])
    else:
        chart_data["series_label"] = chart_data["series"]

    series_domain = [labels.get(col, col) if labels else col for col in y_cols]
    legend_config = {"title": "", "labelColor": CHART_COLOR_BUFF} if len(y_cols) > 1 else None

    st.vega_lite_chart(
        chart_data,
        {
            "mark": {"type": "line", "strokeWidth": 2.5},
            "encoding": {
                "x": {"field": x_col, "type": x_type, "axis": _chart_axis_config()},
                "y": {"field": "value", "type": "quantitative", "axis": _chart_axis_config()},
                "color": {
                    "field": "series_label",
                    "type": "nominal",
                    "scale": {"domain": series_domain, "range": colors},
                    "legend": legend_config,
                },
                "tooltip": [
                    {"field": x_col, "type": x_type, "title": "Fecha"},
                    {"field": "series_label", "type": "nominal", "title": "Serie"},
                    {"field": "value", "type": "quantitative", "title": "Valor", "format": ",.2f"},
                ],
            },
            "view": {"stroke": None, "fill": "transparent"},
            "config": {"background": "transparent"},
            "height": 350,
        },
        use_container_width=True,
    )


def render_investment_timeseries_chart(data: pd.DataFrame, title: str) -> None:
    if data.empty:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    required_cols = {"asof", "market_value", "invested_cost_fifo", "gain_loss"}
    if not required_cols.issubset(set(data.columns)):
        st.caption("No hay datos suficientes para esta grafica.")
        return

    working = data.copy()
    working["asof"] = pd.to_datetime(working["asof"], errors="coerce")
    working["market_value"] = pd.to_numeric(working["market_value"], errors="coerce")
    working["invested_cost_fifo"] = pd.to_numeric(working["invested_cost_fifo"], errors="coerce")
    working["gain_loss"] = pd.to_numeric(working["gain_loss"], errors="coerce")
    working = working.dropna(subset=["asof", "market_value", "invested_cost_fifo", "gain_loss"])
    if working.empty:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    st.markdown(f"##### {title}")
    st.vega_lite_chart(
        working,
        {
            "layer": [
                {
                    "transform": [
                        {
                            "fold": ["market_value", "invested_cost_fifo"],
                            "as": ["series", "value"],
                        }
                    ],
                    "mark": {"type": "line", "strokeWidth": 2.6},
                    "encoding": {
                        "x": {"field": "asof", "type": "temporal", "axis": _chart_axis_config()},
                        "y": {"field": "value", "type": "quantitative", "axis": _chart_axis_config()},
                        "color": {
                            "field": "series",
                            "type": "nominal",
                            "scale": {
                                "domain": ["market_value", "invested_cost_fifo"],
                                "range": [CHART_COLOR_BUFF, CHART_COLOR_ANTIQUE],
                            },
                            "legend": {"title": "", "labelColor": CHART_COLOR_BUFF},
                        },
                        "tooltip": [
                            {"field": "asof", "type": "temporal", "title": "Fecha"},
                            {"field": "series", "type": "nominal", "title": "Serie"},
                            {"field": "value", "type": "quantitative", "title": "Valor", "format": ",.2f"},
                        ],
                    },
                },
                {
                    "mark": {
                        "type": "point",
                        "filled": True,
                        "size": 64,
                        "stroke": "rgba(204, 156, 113, 0.25)",
                        "strokeWidth": 1,
                    },
                    "encoding": {
                        "x": {"field": "asof", "type": "temporal"},
                        "y": {"field": "market_value", "type": "quantitative"},
                        "color": {
                            "condition": {"test": "datum.gain_loss >= 0", "value": CHART_COLOR_EBONY},
                            "value": CHART_COLOR_CHESTNUT,
                        },
                        "tooltip": [
                            {"field": "asof", "type": "temporal", "title": "Fecha"},
                            {
                                "field": "market_value",
                                "type": "quantitative",
                                "title": "Valor de mercado",
                                "format": ",.2f",
                            },
                            {
                                "field": "invested_cost_fifo",
                                "type": "quantitative",
                                "title": "Costo invertido",
                                "format": ",.2f",
                            },
                            {
                                "field": "gain_loss",
                                "type": "quantitative",
                                "title": "Ganancia/Perdida",
                                "format": ",.2f",
                            },
                        ],
                    },
                },
            ],
            "view": {"stroke": None, "fill": "transparent"},
            "config": {"background": "transparent"},
            "height": 360,
        },
        use_container_width=True,
    )
    st.caption(
        "Puntos verdes: periodo en ganancia. Puntos terracota: periodo en perdida."
    )


def render_bar_series_chart(
    data: pd.DataFrame,
    category_col: str,
    value_col: str,
    color: str,
    *,
    sort: str | None = "-y",
) -> None:
    if data.empty:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    working = data.copy()
    if category_col not in working.columns:
        working = working.reset_index()
    if category_col not in working.columns:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    working[value_col] = pd.to_numeric(working[value_col], errors="coerce")
    working = working.dropna(subset=[value_col])
    if working.empty:
        st.caption("No hay datos suficientes para esta grafica.")
        return

    x_encoding = {"field": category_col, "type": "nominal", "axis": _chart_axis_config()}
    if sort is not None:
        x_encoding["sort"] = sort

    st.vega_lite_chart(
        working[[category_col, value_col]],
        {
            "mark": {"type": "bar", "cornerRadiusTopLeft": 4, "cornerRadiusTopRight": 4},
            "encoding": {
                "x": x_encoding,
                "y": {"field": value_col, "type": "quantitative", "axis": _chart_axis_config()},
                "color": {"value": color},
                "tooltip": [
                    {"field": category_col, "type": "nominal", "title": "Categoria"},
                    {"field": value_col, "type": "quantitative", "title": "Valor", "format": ",.2f"},
                ],
            },
            "view": {"stroke": None, "fill": "transparent"},
            "config": {"background": "transparent"},
            "height": 350,
        },
        use_container_width=True,
    )


def style_dataframe_palette(df: pd.DataFrame):
    return (
        df.style.set_table_styles(
            [
                {
                    "selector": "th",
                    "props": [
                        ("background-color", TABLE_BG_HEADER),
                        ("color", CHART_COLOR_BUFF),
                        ("border-color", TABLE_BORDER),
                    ],
                },
                {
                    "selector": "th.row_heading, th.blank",
                    "props": [
                        ("background-color", TABLE_BG_HEADER),
                        ("color", CHART_COLOR_BUFF),
                        ("border-color", TABLE_BORDER),
                    ],
                },
                {
                    "selector": "td",
                    "props": [
                        ("background-color", TABLE_BG),
                        ("color", CHART_COLOR_ANTIQUE),
                        ("border-color", TABLE_BORDER),
                    ],
                },
            ],
            overwrite=False,
        )
        .set_properties(**{"background-color": TABLE_BG, "color": CHART_COLOR_ANTIQUE})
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


def post_trade(payload: dict) -> dict:
    return api_post("/trades", payload)


def load_portfolio_performance(resolution: str) -> dict:
    return api_get(f"/performance/portfolio?resolution={resolution}")


def load_symbol_performance(symbol: str, resolution: str) -> dict:
    return api_get(f"/performance/symbol/{symbol}?resolution={resolution}")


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

st.subheader("Registrar operacion (BUY/SELL)")
with st.form("trade_form"):
    trade_row_top = st.columns(3, gap="large")
    with trade_row_top[0]:
        trade_side = st.radio("Tipo", ["BUY", "SELL"], horizontal=True, key="trade_side")
    with trade_row_top[1]:
        trade_currency = st.selectbox("Moneda", ["USD", "MXN"], key="trade_currency")
    with trade_row_top[2]:
        trade_date_value = st.date_input("Fecha de operacion", value=date.today(), key="trade_date")

    trade_symbol_input = st.text_input("Symbol", value="", key="trade_symbol").strip().upper()
    trade_symbol = trade_symbol_input
    trade_suggestions: list[dict] = []
    if trade_symbol_input:
        try:
            trade_suggestions = rank_suggestions(trade_symbol_input, load_symbol_search(trade_symbol_input))
        except httpx.HTTPError:
            trade_suggestions = []
    if trade_suggestions:
        trade_options = [format_symbol_option(item) for item in trade_suggestions]
        trade_selected = st.selectbox("Suggestions", trade_options, index=0, key="trade_suggest")
        selected_symbol = trade_selected.split(" - ", 1)[0].strip()
        if selected_symbol:
            trade_symbol = selected_symbol

    trade_row_mid = st.columns(3, gap="large")
    with trade_row_mid[0]:
        trade_quantity = st.number_input("Cantidad", min_value=0.0, step=1.0, value=0.0, key="trade_qty")
    with trade_row_mid[1]:
        trade_price = st.number_input(
            f"Precio ({trade_currency})",
            min_value=0.0,
            step=0.01,
            value=0.0,
            key="trade_price",
        )
    with trade_row_mid[2]:
        trade_fees = st.number_input(
            f"Fees ({trade_currency})",
            min_value=0.0,
            step=0.01,
            value=0.0,
            key="trade_fees",
        )

    trade_notes = st.text_input("Notas (opcional)", value="", key="trade_notes")
    trade_submit = st.form_submit_button("Guardar operacion", type="primary")

if trade_submit:
    if not trade_symbol:
        st.error("Symbol is required.")
    elif trade_quantity <= 0:
        st.error("Cantidad debe ser mayor a 0.")
    else:
        payload = {
            "symbol": trade_symbol,
            "side": trade_side,
            "trade_date": trade_date_value.isoformat(),
            "quantity": float(trade_quantity),
            "price": float(trade_price),
            "currency": trade_currency,
            "fees": float(trade_fees),
            "notes": trade_notes.strip() or None,
        }
        try:
            saved = post_trade(payload)
            st.success(
                f"Operacion guardada para {saved['trade']['symbol']} ({saved['trade']['side']}) y backfill aplicado desde {saved['recomputed_from']}."
            )
            st.rerun()
        except httpx.HTTPStatusError as exc:
            detail = str(exc)
            if exc.response is not None:
                try:
                    detail = exc.response.json().get("detail", exc.response.text)
                except ValueError:
                    detail = exc.response.text
            st.error(f"No se pudo guardar la operacion: {detail}")
        except httpx.HTTPError as exc:
            st.error(f"No se pudo guardar la operacion: {exc}")

usd_value = float(totals.get("value_usd", 0) or 0)
usd_value_in_mxn = totals.get("value_usd_in_mxn")
if usd_value_in_mxn is None:
    usd_value_in_mxn = convert_amount(usd_value, "USD_TO_MXN", effective_rate)
gain_loss_total = totals.get("gain_loss", 0.0)
gain_loss_pct = totals.get("gain_loss_pct")
total_mxn = totals.get("total_portfolio_mxn")
total_usd = totals.get("total_portfolio_usd")
kpi_items = [
    {"id": "asof", "label": "As Of", "value": dashboard.get("asof", "-"), "delta": None},
    {"id": "usd_value", "label": "USD Value", "value": f"${usd_value:,.2f}", "delta": None},
    {
        "id": "usd_to_mxn",
        "label": "USD -> MXN",
        "value": f"${usd_value_in_mxn:,.2f}" if usd_value_in_mxn is not None else "N/A",
        "delta": None,
    },
    {
        "id": "total_invertido",
        "label": "Total Invertido",
        "value": f"${totals.get('invested_amount', 0):,.2f}",
        "delta": None,
    },
    {
        "id": "ganancia_perdida",
        "label": "Ganancia / Perdida",
        "value": f"${gain_loss_total:,.2f}",
        "delta": (f"{gain_loss_pct:,.2f}%" if gain_loss_pct is not None else None),
    },
    {"id": "total_mxn", "label": "Total MXN", "value": f"${total_mxn:,.2f}" if total_mxn is not None else "N/A", "delta": None},
    {"id": "total_usd", "label": "Total USD", "value": f"${total_usd:,.2f}" if total_usd is not None else "N/A", "delta": None},
]

kpi_by_id = {item["id"]: item for item in kpi_items}
default_kpi_order = [item["id"] for item in kpi_items]
if "kpi_order" not in st.session_state:
    st.session_state["kpi_order"] = default_kpi_order.copy()
if "kpi_visible" not in st.session_state:
    st.session_state["kpi_visible"] = default_kpi_order.copy()
if "kpi_columns" not in st.session_state:
    st.session_state["kpi_columns"] = 4

current_order = [item_id for item_id in st.session_state["kpi_order"] if item_id in kpi_by_id]
current_order += [item_id for item_id in default_kpi_order if item_id not in current_order]
st.session_state["kpi_order"] = current_order
current_visible = [item_id for item_id in st.session_state["kpi_visible"] if item_id in kpi_by_id]
st.session_state["kpi_visible"] = current_visible or default_kpi_order.copy()

label_by_id = {item["id"]: item["label"] for item in kpi_items}
id_by_label = {item["label"]: item["id"] for item in kpi_items}
ordered_labels = [label_by_id[item_id] for item_id in st.session_state["kpi_order"]]
default_visible_labels = [
    label_by_id[item_id]
    for item_id in st.session_state["kpi_order"]
    if item_id in st.session_state["kpi_visible"]
]

with st.expander("Personalizar KPIs", expanded=False):
    selected_labels = st.multiselect(
        "KPIs visibles",
        options=ordered_labels,
        default=default_visible_labels,
        help="Selecciona los KPIs que quieres mostrar.",
    )
    selected_ids = [id_by_label[label] for label in ordered_labels if label in selected_labels]
    if selected_ids:
        st.session_state["kpi_visible"] = selected_ids

    selected_move_label = st.selectbox(
        "Mover KPI",
        options=ordered_labels,
        help="Elige una tarjeta y usa subir/bajar para reordenar.",
    )
    move_left, move_mid, move_right = st.columns([1, 1, 1.35], gap="small")
    move_up = move_left.button("Subir", use_container_width=True)
    move_down = move_mid.button("Bajar", use_container_width=True)
    columns_per_row = move_right.select_slider(
        "Columnas por fila",
        options=[2, 3, 4],
        value=int(st.session_state.get("kpi_columns", 4)),
    )
    st.session_state["kpi_columns"] = columns_per_row
    reset_kpi_view = st.button("Restaurar vista KPI", use_container_width=True)

    if reset_kpi_view:
        st.session_state["kpi_order"] = default_kpi_order.copy()
        st.session_state["kpi_visible"] = default_kpi_order.copy()
        st.session_state["kpi_columns"] = 4
        st.rerun()

    if move_up or move_down:
        move_id = id_by_label[selected_move_label]
        reorder = st.session_state["kpi_order"][:]
        position = reorder.index(move_id)
        if move_up and position > 0:
            reorder[position], reorder[position - 1] = reorder[position - 1], reorder[position]
        if move_down and position < len(reorder) - 1:
            reorder[position], reorder[position + 1] = reorder[position + 1], reorder[position]
        st.session_state["kpi_order"] = reorder
        st.rerun()

render_kpi_ids = [
    item_id
    for item_id in st.session_state["kpi_order"]
    if item_id in st.session_state["kpi_visible"]
]
if render_kpi_ids:
    kpi_columns = int(st.session_state.get("kpi_columns", 4))
    for row_start in range(0, len(render_kpi_ids), kpi_columns):
        row_columns = st.columns(kpi_columns, gap="small")
        for offset in range(kpi_columns):
            item_idx = row_start + offset
            if item_idx >= len(render_kpi_ids):
                continue
            item = kpi_by_id[render_kpi_ids[item_idx]]
            with row_columns[offset]:
                st.metric(item["label"], item["value"], delta=item["delta"])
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
            style_dataframe_palette(positions_df),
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

        st.markdown("#### Inversion vs tiempo")
        resolution_label = st.radio(
            "Resolucion",
            ["dia", "mes", "year"],
            horizontal=True,
            key="timeseries_resolution",
        )
        resolution = {"dia": "day", "mes": "month", "year": "year"}[resolution_label]

        ts_left, ts_right = st.columns(2, gap="large")
        with ts_left:
            try:
                portfolio_perf = load_portfolio_performance(resolution)
                portfolio_timeline = portfolio_perf.get("timeline", [])
            except httpx.HTTPError as exc:
                portfolio_timeline = []
                st.caption(f"No se pudo cargar inversion total: {exc}")

            if portfolio_timeline:
                portfolio_df = pd.DataFrame(portfolio_timeline)
                render_investment_timeseries_chart(
                    portfolio_df,
                    "Inversion total vs tiempo",
                )
            else:
                st.caption(
                    "No hay historico total todavia. Guarda operaciones con fecha y ejecuta refresh."
                )

        with ts_right:
            symbol_options = sorted(positions_df["symbol"].dropna().astype(str).unique().tolist())
            if not symbol_options:
                st.caption("No hay simbolos disponibles para el detalle.")
            else:
                selected_symbol = st.selectbox(
                    "Simbolo",
                    symbol_options,
                    index=0,
                    key="timeseries_symbol",
                )
                try:
                    symbol_perf = load_symbol_performance(selected_symbol, resolution)
                    symbol_timeline = symbol_perf.get("timeline", [])
                except httpx.HTTPError as exc:
                    symbol_timeline = []
                    st.caption(f"No se pudo cargar historial de {selected_symbol}: {exc}")

                if symbol_timeline:
                    symbol_df = pd.DataFrame(symbol_timeline)
                    render_investment_timeseries_chart(
                        symbol_df,
                        f"Inversion por simbolo vs tiempo ({selected_symbol})",
                    )
                else:
                    st.caption(
                        f"No hay historico por simbolo para {selected_symbol} en esta resolucion."
                    )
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
                    render_line_series_chart(
                        history_df,
                        "asof",
                        ["price"],
                        [CHART_COLOR_ANTIQUE],
                        labels={"price": "price"},
                    )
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
                st.caption("Proyeccion mensual estimada")
                render_bar_series_chart(
                    monthly_rollup,
                    "month",
                    "estimated_amount",
                    CHART_COLOR_EBONY,
                    sort=None,
                )

            st.dataframe(
                style_dataframe_palette(dividends_df),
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
            style_dataframe_palette(holdings_df),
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
