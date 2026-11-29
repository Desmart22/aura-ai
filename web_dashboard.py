"""AURA AI control center (blue theme, password protected).

Streamlit Community Cloud main file: web_dashboard.py
App secrets needed:
  ALPACA_API_KEY, ALPACA_SECRET_KEY, AURA_MODE, DASHBOARD_PASSWORD,
  GH_TOKEN (GitHub token: Actions + Variables read/write), GH_REPO ("owner/repo")
"""
import hmac
import html
import os
import re
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import streamlit as st
from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest, GetPortfolioHistoryRequest

import broker
import config

st.set_page_config(page_title="AURA AI", page_icon="💠", layout="centered")

LAGOS = timezone(timedelta(hours=1))

CSS = """
<style>
:root { --bg1:#040a1c; --bg2:#0a1a44; --bg3:#0d2a6b; --blue:#2f7bff; --blue2:#5aa2ff;
        --text:#eaf2ff; --muted:#9db6e6; --good:#2fd38a; --bad:#ff5d6c; }
.stApp { background: linear-gradient(165deg, var(--bg1) 0%, var(--bg2) 55%, var(--bg3) 100%);
         color: var(--text); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.2rem; max-width: 760px; }
h1, h2, h3, h4, p, label, .stMarkdown { color: var(--text); }
.hero { background: linear-gradient(135deg, #1f5fe0 0%, #2f7bff 55%, #5aa2ff 100%);
        border-radius: 20px; padding: 22px 22px 18px; margin-bottom: 14px;
        box-shadow: 0 10px 30px rgba(47,123,255,.35); }
.hero h1 { margin: 0; font-size: 2rem; letter-spacing: .5px; color: #fff; }
.hero p { margin: 4px 0 0; color: #dbe9ff; font-size: .95rem; }
.badge { display: inline-block; padding: 4px 12px; border-radius: 999px; font-size: .78rem;
         font-weight: 700; letter-spacing: .6px; margin-right: 6px; }
.badge.run { background: rgba(47,211,138,.18); color: var(--good); border: 1px solid var(--good); }
.badge.stop { background: rgba(255,93,108,.15); color: var(--bad); border: 1px solid var(--bad); }
.badge.mode { background: rgba(255,255,255,.18); color: #fff; border: 1px solid rgba(255,255,255,.4); }
.badge.live { background: rgba(255,93,108,.25); color: #fff; border: 1px solid var(--bad); }
.section { color: var(--blue2); font-weight: 700; letter-spacing: 1px; font-size: .8rem;
           text-transform: uppercase; margin: 22px 0 8px; }
[data-testid="stMetric"] { background: rgba(47,123,255,.12); border: 1px solid rgba(90,162,255,.35);
        border-radius: 16px; padding: 14px 16px; }
[data-testid="stMetricLabel"] { color: var(--muted); }
.stButton > button { background: linear-gradient(90deg, #2f7bff, #5aa2ff) !important;
        color: #fff !important; border: 0 !important; border-radius: 12px !important;
        font-weight: 700 !important; padding: .65rem 1rem !important; width: 100%; }
[data-testid="stBaseButton-secondary"] { background: transparent !important;
        border: 1px solid var(--bad) !important; color: #ff8a95 !important; }
.panel { background: rgba(15,37,87,.75); border: 1px solid rgba(90,162,255,.30);
         border-radius: 16px; padding: 14px 16px; margin-bottom: 10px; color: var(--text); }
.tbl-wrap { overflow-x: auto; background: rgba(15,37,87,.55); border-radius: 14px;
            border: 1px solid rgba(90,162,255,.25); }
.aura-table { width: 100%; border-collapse: collapse; font-size: .85rem; color: var(--text); }
.aura-table th { text-align: left; color: var(--muted); font-weight: 600; padding: 9px 10px;
                 border-bottom: 1px solid rgba(90,162,255,.3); white-space: nowrap; }
.aura-table td { padding: 8px 10px; border-bottom: 1px solid rgba(90,162,255,.12);
                 white-space: nowrap; }
.good { color: var(--good); font-weight: 600; }
.bad { color: var(--bad); font-weight: 600; }
.note { color: var(--muted); font-size: .85rem; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# --- Password gate --------------------------------------------------------
PASSWORD = os.getenv("DASHBOARD_PASSWORD", "")
if not PASSWORD:
    st.error("Dashboard locked: add DASHBOARD_PASSWORD to the app secrets.")
    st.stop()

if not st.session_state.get("authed"):
    st.markdown('<div class="hero"><h1>AURA AI</h1><p>Sign in to continue</p></div>',
                unsafe_allow_html=True)
    entered = st.text_input("Password", type="password")
    if entered:
        if hmac.compare_digest(entered, PASSWORD):
            st.session_state["authed"] = True
            st.rerun()
        else:
            st.error("Wrong password")
    st.stop()

# --- GitHub variables (this is how the site controls the bot) -------------
GH_TOKEN = os.getenv("GH_TOKEN", "")
GH_REPO = os.getenv("GH_REPO", "")
GH_READY = bool(GH_TOKEN and GH_REPO)
HEAD = {"Authorization": f"Bearer {GH_TOKEN}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28"}
VAR_URL = f"https://api.github.com/repos/{GH_REPO}/actions/variables"


def gh_vars() -> dict:
    r = requests.get(VAR_URL, headers=HEAD, params={"per_page": 50}, timeout=15)
    r.raise_for_status()
    return {v["name"]: v["value"] for v in r.json().get("variables", [])}


def gh_set(name: str, value) -> None:
    body = {"name": name, "value": str(value)}
    r = requests.patch(f"{VAR_URL}/{name}", headers=HEAD, json=body, timeout=15)
    if r.status_code == 404:
        r = requests.post(VAR_URL, headers=HEAD, json=body, timeout=15)
    r.raise_for_status()


def gh_scan_now() -> bool:
    url = f"https://api.github.com/repos/{GH_REPO}/actions/workflows/aura.yml/dispatches"
    r = requests.post(url, headers=HEAD, json={"ref": "main"}, timeout=15)
    return r.status_code == 204


# --- Helpers --------------------------------------------------------------
def val(x):
    return getattr(x, "value", x)


def pl(x: float, pct: bool = False) -> str:
    cls = "good" if x >= 0 else "bad"
    text = f"{x:+,.2f}%" if pct else f"{x:+,.2f}"
    return f'<span class="{cls}">{text}</span>'


def render_table(df: pd.DataFrame) -> None:
    html_table = df.to_html(index=False, border=0, classes="aura-table", escape=False)
    st.markdown(f'<div class="tbl-wrap">{html_table}</div>', unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="section">{html.escape(title)}</div>', unsafe_allow_html=True)


# --- Load data ------------------------------------------------------------
try:
    acct = broker.account()
except Exception as exc:
    st.error(f"Could not reach Alpaca: {exc}")
    st.stop()

settings, settings_error = {}, ""
if GH_READY:
    try:
        settings = gh_vars()
    except Exception as exc:
        settings_error = str(exc)

paused = settings.get("AURA_PAUSED", "false") == "true"
active_symbols = [s for s in settings.get("AURA_SYMBOLS", "").split(",") if s] or config.SYMBOLS
try:
    max_trades = int(settings.get("AURA_MAX_TRADES", "0") or 0)
except ValueError:
    max_trades = 0
start_ts = settings.get("AURA_START_TS", "")
try:
    start_equity = float(settings.get("AURA_START_EQUITY", "") or 0)
except ValueError:
    start_equity = 0.0

try:
    clock = broker.client().get_clock()
except Exception:
    clock = None

try:
    pos = broker.positions()
except Exception:
    pos = {}

# --- Header ---------------------------------------------------------------
mode_badge = ('<span class="badge mode">PAPER · FAKE MONEY</span>' if config.PAPER
              else '<span class="badge live">LIVE · REAL MONEY</span>')
run_badge = ('<span class="badge stop">STOPPED</span>' if paused
             else '<span class="badge run">RUNNING</span>')
market_txt = ""
if clock is not None:
    market_txt = "US market open now" if clock.is_open else "US market closed"
st.markdown(f"""
<div class="hero">
  <h1>AURA AI</h1>
  <p>Automated trading control center</p>
  <div style="margin-top:12px">{run_badge}{mode_badge}</div>
  <p style="margin-top:10px">{html.escape(market_txt)}</p>
</div>
""", unsafe_allow_html=True)

if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))

# --- Profit ---------------------------------------------------------------
section("Profit")
open_pl = sum(float(p.unrealized_pl) for p in pos.values()) if pos else 0.0
day_pl = acct["equity"] - acct["last_equity"]
since_start = (acct["equity"] - start_equity) if start_equity else None

m1, m2 = st.columns(2)
m1.metric("Since you pressed Start",
          f"${since_start:+,.2f}" if since_start is not None else "Press Start")
m2.metric("Open trades now", f"${open_pl:+,.2f}")
m3, m4 = st.columns(2)
m3.metric("Today", f"${day_pl:+,.2f}")
m4.metric("Account value", f"${acct['equity']:,.2f}")

# --- Trade counter --------------------------------------------------------
section("Trades")
if max_trades > 0 and start_ts:
    try:
        used = broker.buys_since(start_ts)
    except Exception:
        used = 0
    remaining = max(0, max_trades - used)
    st.markdown(f'<div class="panel"><b>{used}</b> of <b>{max_trades}</b> trades taken · '
                f'<b>{remaining}</b> remaining</div>', unsafe_allow_html=True)
    st.progress(min(1.0, used / max_trades))
else:
    st.markdown('<div class="panel note">No trade limit set. Choose one below and press Start.</div>',
                unsafe_allow_html=True)

# --- Controls -------------------------------------------------------------
section("Controls")
if not GH_READY:
    st.warning("Start/Stop needs GH_TOKEN and GH_REPO in the app secrets.")
elif settings_error:
    st.warning(f"Could not read bot settings from GitHub: {settings_error}")

popular = ["AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "AMD", "NFLX", "DIS",
           "SPY", "QQQ"]
options = sorted(set(popular) | set(config.SYMBOLS) | set(active_symbols))
chosen = st.multiselect("Stocks / ETFs to trade", options, default=active_symbols)
extra = st.text_input("Add other tickers (comma separated)", placeholder="e.g. COST, JPM")
trade_limit = st.number_input("Number of trades to take, then stop buying",
                              min_value=1, max_value=50, value=max_trades or 5, step=1)

c1, c2 = st.columns(2)
start_clicked = c1.button("▶ Start", type="primary", disabled=not GH_READY)
stop_clicked = c2.button("■ Stop", disabled=not GH_READY)

if start_clicked:
    extras = [t.strip().upper() for t in extra.split(",") if t.strip()]
    bad = [t for t in extras if not re.fullmatch(r"[A-Z.]{1,6}", t)]
    symbols = list(dict.fromkeys(chosen + [t for t in extras if t not in bad]))
    if bad:
        st.error(f"Not valid tickers: {', '.join(bad)}")
    elif not symbols:
        st.error("Choose at least one stock.")
    else:
        try:
            gh_set("AURA_SYMBOLS", ",".join(symbols))
            gh_set("AURA_MAX_TRADES", int(trade_limit))
            gh_set("AURA_START_TS", datetime.now(timezone.utc).isoformat(timespec="seconds"))
            gh_set("AURA_START_EQUITY", f"{acct['equity']:.2f}")
            gh_set("AURA_PAUSED", "false")
            scanned = gh_scan_now()
            st.session_state["flash"] = (
                f"Started: {', '.join(symbols)}, up to {int(trade_limit)} trades."
                + (" First scan requested." if scanned else
                   " It will scan at the next hour while the market is open."))
            st.rerun()
        except Exception as exc:
            st.error(f"Could not start: {exc}")

if stop_clicked:
    try:
        gh_set("AURA_PAUSED", "true")
        st.session_state["flash"] = ("Stopped. No new trades will be placed. Open trades keep "
                                     "their stop loss and take profit at Alpaca.")
        st.rerun()
    except Exception as exc:
        st.error(f"Could not stop: {exc}")

if GH_READY and st.button("Scan now", key="scan_now", type="primary", disabled=paused):
    st.success("Scan requested. Check back in a minute.") if gh_scan_now() \
        else st.error("Could not request a scan. Check the GH_TOKEN Actions permission.")

st.markdown(f'<div class="note">Watching: {html.escape(", ".join(active_symbols))}. '
            f'Each trade has a {config.STOP_LOSS_PCT:.0%} stop loss and '
            f'{config.TAKE_PROFIT_PCT:.0%} take profit. The bot checks hourly while the US '
            f'market is open (15:30 to 22:00 Lagos time in winter).</div>',
            unsafe_allow_html=True)

# --- Open positions + profit preview --------------------------------------
section("Open trades and profit preview")
if pos:
    rows = []
    for s, p in pos.items():
        qty = float(p.qty)
        cost = qty * float(p.avg_entry_price)
        rows.append({
            "Stock": html.escape(s),
            "Qty": f"{qty:g}",
            "Bought at": f"{float(p.avg_entry_price):,.2f}",
            "Now P&L $": pl(float(p.unrealized_pl)),
            "Now P&L %": pl(float(p.unrealized_plpc) * 100, pct=True),
            "If target hit": pl(cost * config.TAKE_PROFIT_PCT),
            "If stop hit": pl(-cost * config.STOP_LOSS_PCT),
        })
    render_table(pd.DataFrame(rows))
else:
    st.markdown('<div class="panel note">No open trades right now.</div>', unsafe_allow_html=True)

# --- Equity chart ---------------------------------------------------------
section("Account value, last month")
try:
    hist = broker.client().get_portfolio_history(
        GetPortfolioHistoryRequest(period="1M", timeframe="1D"))
    pts = [(datetime.fromtimestamp(t, tz=timezone.utc), e)
           for t, e in zip(hist.timestamp, hist.equity) if e is not None]
    if len(pts) > 1:
        st.line_chart(pd.DataFrame(pts, columns=["Date", "Value"]).set_index("Date"),
                      color="#5aa2ff")
    else:
        st.markdown('<div class="panel note">Not enough history yet.</div>', unsafe_allow_html=True)
except Exception:
    st.markdown('<div class="panel note">History not available yet.</div>', unsafe_allow_html=True)

# --- Recent orders --------------------------------------------------------
section("Recent orders (Lagos time)")
try:
    orders = broker.client().get_orders(GetOrdersRequest(status=QueryOrderStatus.ALL, limit=30))
    if orders:
        render_table(pd.DataFrame([{
            "Time": o.submitted_at.astimezone(LAGOS).strftime("%d %b %H:%M") if o.submitted_at else "",
            "Stock": html.escape(str(o.symbol)),
            "Side": html.escape(str(val(o.side)).upper()),
            "Qty": o.qty,
            "Filled at": o.filled_avg_price or "",
            "Status": html.escape(str(val(o.status))),
        } for o in orders]))
    else:
        st.markdown('<div class="panel note">No orders yet. The bot only trades when the '
                    'strategy gives a signal.</div>', unsafe_allow_html=True)
except Exception as exc:
    st.warning(f"Could not load orders: {exc}")

st.button("Refresh", key="refresh", type="primary")
