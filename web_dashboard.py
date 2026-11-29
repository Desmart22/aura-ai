"""AURA AI web dashboard (password protected, reads live from Alpaca).

Deploy on Streamlit Community Cloud with main file: web_dashboard.py
Required app secrets: ALPACA_API_KEY, ALPACA_SECRET_KEY, AURA_MODE, DASHBOARD_PASSWORD
"""
import hmac
import os
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest, GetPortfolioHistoryRequest

import broker
import config

st.set_page_config(page_title="AURA AI", page_icon="📈", layout="centered")

# --- Password gate --------------------------------------------------------
PASSWORD = os.getenv("DASHBOARD_PASSWORD", "")
if not PASSWORD:
    st.error("Dashboard locked: add DASHBOARD_PASSWORD to the app secrets.")
    st.stop()

if not st.session_state.get("authed"):
    st.title("AURA AI")
    entered = st.text_input("Password", type="password")
    if entered:
        if hmac.compare_digest(entered, PASSWORD):
            st.session_state["authed"] = True
            st.rerun()
        else:
            st.error("Wrong password")
    st.stop()


def val(x):
    """Enum -> plain text."""
    return getattr(x, "value", x)


# --- Header ---------------------------------------------------------------
mode = "PAPER (fake money)" if config.PAPER else "LIVE (real money)"
st.title("AURA AI")
st.caption(f"Mode: {mode}  |  Watching: {', '.join(config.SYMBOLS)}")
st.info("The bot runs automatically on GitHub every hour while the US market "
        "is open. To pause it, set the repo variable AURA_PAUSED to true "
        "(GitHub > Settings > Secrets and variables > Actions > Variables).")

# --- Account --------------------------------------------------------------
try:
    acct = broker.account()
    day_pl = acct["equity"] - acct["last_equity"]
    c1, c2 = st.columns(2)
    c1.metric("Equity", f"${acct['equity']:,.2f}", f"{day_pl:+,.2f} today")
    c2.metric("Cash", f"${acct['cash']:,.2f}")
    st.metric("Buying power", f"${acct['buying_power']:,.2f}")
except Exception as exc:
    st.error(f"Could not reach Alpaca: {exc}")
    st.stop()

try:
    st.subheader("Market")
    clock = broker.client().get_clock()
    st.write("Open now" if clock.is_open else f"Closed. Next open: {clock.next_open:%a %d %b %H:%M} (New York time)")
except Exception:
    pass

# --- Open positions -------------------------------------------------------
st.subheader("Open positions")
try:
    pos = broker.positions()
    if pos:
        st.dataframe(pd.DataFrame([{
            "Symbol": s,
            "Qty": float(p.qty),
            "Avg price": round(float(p.avg_entry_price), 2),
            "Value": round(float(p.market_value), 2),
            "P&L $": round(float(p.unrealized_pl), 2),
            "P&L %": round(float(p.unrealized_plpc) * 100, 2),
        } for s, p in pos.items()]), use_container_width=True, hide_index=True)
    else:
        st.write("No open positions.")
except Exception as exc:
    st.warning(f"Could not load positions: {exc}")

# --- Equity history -------------------------------------------------------
st.subheader("Equity, last month")
try:
    hist = broker.client().get_portfolio_history(
        GetPortfolioHistoryRequest(period="1M", timeframe="1D"))
    pts = [(datetime.fromtimestamp(t, tz=timezone.utc), e)
           for t, e in zip(hist.timestamp, hist.equity) if e is not None]
    if len(pts) > 1:
        df = pd.DataFrame(pts, columns=["Date", "Equity"]).set_index("Date")
        st.line_chart(df)
    else:
        st.write("Not enough history yet.")
except Exception as exc:
    st.write(f"History not available yet ({exc}).")

# --- Recent orders --------------------------------------------------------
st.subheader("Recent orders")
try:
    orders = broker.client().get_orders(
        GetOrdersRequest(status=QueryOrderStatus.ALL, limit=50))
    if orders:
        st.dataframe(pd.DataFrame([{
            "Time": o.submitted_at.strftime("%d %b %H:%M") if o.submitted_at else "",
            "Symbol": o.symbol,
            "Side": str(val(o.side)).upper(),
            "Qty": o.qty,
            "Filled": o.filled_qty,
            "Avg fill": o.filled_avg_price,
            "Status": val(o.status),
        } for o in orders]), use_container_width=True, hide_index=True)
    else:
        st.write("No orders yet. The bot only trades when the strategy gives a signal.")
except Exception as exc:
    st.warning(f"Could not load orders: {exc}")

st.button("Refresh")
