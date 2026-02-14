import os

import httpx
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")
TIMEOUT = 20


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


st.set_page_config(page_title="Stocks Follow Dashboard", page_icon=":chart_with_upwards_trend:", layout="wide")
st.title("Stocks Follow Dashboard")
st.caption(f"Backend API: {API_BASE_URL}")

top_left, top_right = st.columns([2, 1])
with top_left:
    st.subheader("Add/Update Holding")
    with st.form("holding_form", clear_on_submit=True):
        symbol_input = st.text_input(
            "Ticker",
            placeholder="AAPL",
            key="holding_symbol",
        ).strip().upper()
        suggestions = []
        if symbol_input:
            try:
                suggestions = load_symbol_search(symbol_input)
            except httpx.HTTPError:
                suggestions = []
        if suggestions:
            options = [format_symbol_option(item) for item in suggestions]
            selected = st.selectbox("Suggestions", options, index=0)
            selected_symbol = selected.split(" - ", 1)[0].strip()
            if selected_symbol and selected_symbol != symbol_input:
                st.session_state["holding_symbol"] = selected_symbol
                symbol_input = selected_symbol

        shares = st.number_input("Shares", min_value=0.0, step=1.0, value=0.0)
        avg_cost = st.number_input("Avg Cost (USD)", min_value=0.0, step=0.01, value=0.0)
        submitted = st.form_submit_button("Save Holding")

    if submitted:
        symbol = st.session_state.get("holding_symbol", "").strip().upper()
        if not symbol:
            st.error("Ticker is required.")
        else:
            try:
                saved = api_post("/holdings", {"symbol": symbol, "shares": shares, "avg_cost": avg_cost})
                st.success(f"Saved {saved['symbol']} successfully.")
            except httpx.HTTPError as exc:
                st.error(f"Failed to save holding: {exc}")

with top_right:
    st.subheader("Actions")
    if st.button("Refresh Prices Now", type="primary", use_container_width=True):
        try:
            refresh_result = api_post("/refresh")
            updated_count = len(refresh_result.get("updated", []))
            st.success(f"Refresh done. Updated {updated_count} positions.")
        except httpx.HTTPError as exc:
            st.error(f"Failed to refresh prices: {exc}")

    st.divider()
    st.subheader("Delete Holding")
    delete_symbol = st.text_input("Ticker to delete", placeholder="AAPL").strip().upper()
    confirm_delete = st.checkbox("I understand this will delete the holding and its snapshots.")
    if st.button("Delete Holding", type="secondary", use_container_width=True):
        if not delete_symbol:
            st.error("Ticker is required.")
        elif not confirm_delete:
            st.warning("Please confirm deletion.")
        else:
            try:
                result = httpx.delete(f"{API_BASE_URL}/holdings/{delete_symbol}", timeout=TIMEOUT)
                result.raise_for_status()
                data = result.json()
                st.success(f"Deleted {data['symbol']} and {data['deleted_snapshots']} snapshots.")
            except httpx.HTTPError as exc:
                st.error(f"Failed to delete holding: {exc}")

try:
    dashboard = load_dashboard()
    holdings = load_holdings()
except httpx.HTTPError as exc:
    st.error(f"Could not connect to API: {exc}")
    st.stop()

totals = dashboard.get("totals", {})
positions = dashboard.get("positions", [])

kpi1, kpi2, kpi3, kpi4 = st.columns(4)
kpi1.metric("As Of", dashboard.get("asof", "-"))
kpi2.metric("Portfolio Value", f"${totals.get('value', 0):,.2f}")
kpi3.metric("Unrealized P/L", f"${totals.get('unrealized_pl', 0):,.2f}")
kpi4.metric("Daily P/L", f"${totals.get('daily_pl', 0):,.2f}")

st.subheader("Positions")
if positions:
    positions_df = pd.DataFrame(positions)
    st.dataframe(
        positions_df,
        use_container_width=True,
        column_config={
            "shares": st.column_config.NumberColumn("Shares", format="%.4f"),
            "avg_cost": st.column_config.NumberColumn("Avg Cost", format="$%.2f"),
            "price_today": st.column_config.NumberColumn("Price Today", format="$%.2f"),
            "value": st.column_config.NumberColumn("Value", format="$%.2f"),
            "unrealized_pl": st.column_config.NumberColumn("Unrealized P/L", format="$%.2f"),
            "daily_pl": st.column_config.NumberColumn("Daily P/L", format="$%.2f"),
        },
    )

    chart_df = positions_df[["symbol", "value"]].set_index("symbol")
    st.subheader("Value by Position")
    st.bar_chart(chart_df)
else:
    st.info("No positions found. Add one from the form above.")

st.subheader("Market History (Not Tied to Holdings)")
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
        history_selected = st.selectbox("Suggestions", history_options, index=0)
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

st.subheader("Stock Insights")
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
        insights_selected = st.selectbox("Suggestions", insights_options, index=0, key="insights_suggest")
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
                for item in news_items:
                    headline = item.get("headline") or "Untitled"
                    source = item.get("source") or "Unknown source"
                    st.write(f"{headline} ({source})")
                    if item.get("url"):
                        st.link_button("Open", item["url"])
            else:
                st.caption("No news available for this period.")
        except httpx.HTTPError as exc:
            st.error(f"Failed to load insights: {exc}")

st.subheader("Raw Holdings")
if holdings:
    holdings_df = pd.DataFrame(holdings)
    st.dataframe(
        holdings_df,
        use_container_width=True,
        column_config={
            "shares": st.column_config.NumberColumn("Shares", format="%.4f"),
            "avg_cost": st.column_config.NumberColumn("Avg Cost", format="$%.2f"),
        },
    )
else:
    st.caption("No holdings in database yet.")
