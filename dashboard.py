"""AURA AI dashboard.  Run: streamlit run dashboard.py"""
import pandas as pd
import streamlit as st

import broker
import config
import store

st.set_page_config(page_title="AURA AI", page_icon="📈", layout="wide")
store.init()

mode = "PAPER (fake money)" if config.PAPER else "LIVE (real money)"
st.title("AURA AI")
st.caption(f"Mode: {mode}  |  Symbols: {', '.join(config.SYMBOLS)}")

# --- Pause / resume -------------------------------------------------------
paused = store.is_paused()
col_a, col_b = st.columns([1, 4])
if paused:
    col_b.warning("Bot is PAUSED - it will not place trades.")
    if col_a.button("Resume bot", type="primary"):
        store.set_state("paused", "0")
        st.rerun()
else:
    col_b.success("Bot is RUNNING (if bot.py is started).")
    if col_a.button("Pause bot"):
        store.set_state("paused", "1")
        st.rerun()

# --- Account --------------------------------------------------------------
try:
    acct = broker.account()
    day_pl = acct["equity"] - acct["last_equity"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Equity", f"${acct['equity']:,.2f}", f"{day_pl:+,.2f} today")
    m2.metric("Cash", f"${acct['cash']:,.2f}")
    m3.metric("Buying power", f"${acct['buying_power']:,.2f}")

    st.subheader("Open positions")
    pos = broker.positions()
    if pos:
        st.dataframe(pd.DataFrame([{
            "Symbol": s, "Qty": float(p.qty), "Avg price": float(p.avg_entry_price),
            "Market value": float(p.market_value), "P&L $": float(p.unrealized_pl),
            "P&L %": float(p.unrealized_plpc) * 100} for s, p in pos.items()]),
            use_container_width=True, hide_index=True)
    else:
        st.info("No open positions.")
except Exception as exc:
    st.error(f"Could not reach Alpaca: {exc}")

# --- History --------------------------------------------------------------
eq = store.table("equity", 2000)
if not eq.empty:
    st.subheader("Equity curve")
    eq = eq.iloc[::-1]
    eq["ts"] = pd.to_datetime(eq["ts"])
    st.line_chart(eq.set_index("ts")["equity"])

st.subheader("Recent trades")
trades = store.table("trades", 100)
st.dataframe(trades, use_container_width=True, hide_index=True) if not trades.empty \
    else st.info("No trades yet.")

st.subheader("Bot log")
events = store.table("events", 100)
st.dataframe(events, use_container_width=True, hide_index=True) if not events.empty \
    else st.info("No log entries yet.")

st.button("Refresh")
