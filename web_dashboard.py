"""AURA AI mobile-style control center (blue theme, password protected).

Streamlit Community Cloud main file: web_dashboard.py
App secrets needed:
  ALPACA_API_KEY, ALPACA_SECRET_KEY, AURA_MODE, DASHBOARD_PASSWORD,
  GH_TOKEN (GitHub token: Actions + Variables read/write), GH_REPO ("owner/repo")
"""
import hmac
import html
import os
import re
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import streamlit as st
from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest, GetPortfolioHistoryRequest

import broker
import config

st.set_page_config(page_title="AURA AI", page_icon="aura_icon.png", layout="centered")

LAGOS = timezone(timedelta(hours=1))

CSS = """
<style>
:root { --bg1:#030816; --bg2:#08183f; --bg3:#0c2766; --blue:#2f7bff; --blue2:#5aa2ff;
        --text:#eaf2ff; --muted:#8fa8d8; --good:#2fd38a; --bad:#ff5d6c; }
.stApp { background: radial-gradient(1200px 500px at 50% -10%, #11358a 0%, transparent 60%),
         linear-gradient(170deg, var(--bg1) 0%, var(--bg2) 60%, var(--bg3) 100%); color: var(--text); }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1rem; max-width: 520px; }
h1, h2, h3, h4, p, label, .stMarkdown { color: var(--text); }
.topbar { display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; }
.brand { display:flex; align-items:center; gap:10px; font-weight:800; letter-spacing:1px; font-size:1.15rem; }
.logo { width:34px; height:34px; border-radius:10px; display:flex; align-items:center;
        justify-content:center; background:linear-gradient(135deg,#1f5fe0,#5aa2ff); color:#fff;
        font-weight:900; box-shadow:0 4px 14px rgba(47,123,255,.5); }
.dot { width:10px; height:10px; border-radius:50%; display:inline-block; margin-right:6px; }
.dot.run { background:var(--good); box-shadow:0 0 10px var(--good); }
.dot.stop { background:var(--bad); box-shadow:0 0 10px var(--bad); }
.status { font-size:.8rem; color:var(--muted); font-weight:600; }
.chips { display:grid; grid-template-columns:1fr 1fr 1fr; gap:8px; margin-bottom:12px; }
.chip { background:rgba(47,123,255,.12); border:1px solid rgba(90,162,255,.28); border-radius:14px;
        padding:9px 10px; }
.chip span { display:block; color:var(--muted); font-size:.68rem; }
.chip b { font-size:.95rem; color:var(--text); }
.modes { display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:12px; padding:6px;
         background:rgba(255,255,255,.04); border:1px solid rgba(90,162,255,.2); border-radius:18px; }
.mode { text-align:center; padding:13px 6px; border-radius:13px; font-weight:800; font-size:.8rem;
        letter-spacing:1.5px; color:var(--muted); }
.mode.on { background:linear-gradient(90deg,#2f7bff,#5aa2ff); color:#fff;
           box-shadow:0 6px 20px rgba(47,123,255,.4); }
.balance { position:relative; overflow:hidden; border-radius:22px; padding:20px 20px 16px;
           background:linear-gradient(145deg,#0f2a6e 0%,#0a1b4a 100%);
           border:1px solid rgba(90,162,255,.35); margin-bottom:14px; }
.balance:after { content:""; position:absolute; right:-40px; top:-40px; width:190px; height:190px;
           border-radius:50%; background:radial-gradient(circle,rgba(90,162,255,.45),transparent 70%); }
.balance .lbl { color:var(--muted); font-size:.85rem; position:relative; z-index:1; }
.balance .amt { font-size:2.3rem; font-weight:800; margin:2px 0 14px; position:relative; z-index:1; }
.stats { display:grid; grid-template-columns:1.4fr 1fr 1fr; gap:10px; position:relative; z-index:1; }
.stat span { display:block; color:var(--muted); font-size:.72rem; }
.stat b { font-size:1.05rem; }
.panel { background:rgba(15,37,87,.75); border:1px solid rgba(90,162,255,.30);
         border-radius:16px; padding:13px 16px; margin-bottom:10px; color:var(--text); }
.section { color:var(--blue2); font-weight:700; letter-spacing:1px; font-size:.78rem;
           text-transform:uppercase; margin:18px 0 8px; }
.stButton > button { background:linear-gradient(90deg,#2f7bff,#5aa2ff) !important; color:#fff !important;
        border:0 !important; border-radius:14px !important; font-weight:800 !important;
        padding:.85rem 1rem !important; width:100%; font-size:1rem !important;
        box-shadow:0 8px 24px rgba(47,123,255,.4) !important; }
[data-testid="stBaseButton-secondary"] { background:transparent !important; box-shadow:none !important;
        border:1px solid var(--bad) !important; color:#ff8a95 !important; }
[data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:10px !important; }
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
[data-testid="stHorizontalBlock"] > [data-testid="column"] { min-width:0 !important;
        width:auto !important; flex:1 1 0 !important; }
.stButton { width:100% !important; }
.st-key-start_btn, .st-key-stop_btn { width:100% !important; max-width:100% !important; }
.st-key-start_btn .stButton, .st-key-stop_btn .stButton,
.st-key-start_btn [data-testid="stButton"], .st-key-stop_btn [data-testid="stButton"] {
        width:100% !important; }
.st-key-start_btn button, .st-key-stop_btn button { width:100% !important; min-height:3.2rem;
        justify-content:center; }
.st-key-start_btn button { background:linear-gradient(90deg,#12a05f,#2fd38a) !important;
        color:#03241a !important; border:0 !important; width:100% !important;
        box-shadow:0 8px 24px rgba(47,211,138,.35) !important; }
.st-key-stop_btn button, .st-key-stop_btn [data-testid="stBaseButton-secondary"] {
        background:linear-gradient(90deg,#d62f41,#ff5d6c) !important; color:#fff !important;
        border:0 !important; width:100% !important;
        box-shadow:0 8px 24px rgba(255,93,108,.35) !important; }
button[data-baseweb="tab"] { color:var(--muted); }
button[data-baseweb="tab"][aria-selected="true"] { color:#fff; }
.tbl-wrap { overflow-x:auto; background:rgba(15,37,87,.55); border-radius:14px;
            border:1px solid rgba(90,162,255,.25); }
.aura-table { width:100%; border-collapse:collapse; font-size:.82rem; color:var(--text); }
.aura-table th { text-align:left; color:var(--muted); font-weight:600; padding:9px 10px;
                 border-bottom:1px solid rgba(90,162,255,.3); white-space:nowrap; }
.aura-table td { padding:8px 10px; border-bottom:1px solid rgba(90,162,255,.12); white-space:nowrap; }
.good { color:var(--good); font-weight:700; }
.bad { color:var(--bad); font-weight:700; }
.note { color:var(--muted); font-size:.82rem; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# --- Password gate --------------------------------------------------------
PASSWORD = os.getenv("DASHBOARD_PASSWORD", "")
if not PASSWORD:
    st.error("Dashboard locked: add DASHBOARD_PASSWORD to the app secrets.")
    st.stop()

if not st.session_state.get("authed"):
    st.markdown('<div class="topbar"><div class="brand"><div class="logo">A</div>AURA AI</div></div>',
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


def signed_money(x: float) -> str:
    cls = "good" if x >= 0 else "bad"
    sign = "+" if x >= 0 else "-"
    return f'<span class="{cls}">{sign}${abs(x):,.2f}</span>'


def render_table(df: pd.DataFrame) -> None:
    html_table = df.to_html(index=False, border=0, classes="aura-table", escape=False)
    st.markdown(f'<div class="tbl-wrap">{html_table}</div>', unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="section">{html.escape(title)}</div>', unsafe_allow_html=True)


@st.cache_data(ttl=60, show_spinner=False)
def trade_stats() -> dict:
    """Pair buys with sells (first in, first out) from Alpaca's last 500 closed orders."""
    orders = broker.client().get_orders(
        GetOrdersRequest(status=QueryOrderStatus.CLOSED, limit=500))
    fills = [o for o in orders
             if o.filled_at and o.filled_avg_price and float(o.filled_qty or 0) > 0]
    fills.sort(key=lambda o: o.filled_at)
    lots = defaultdict(deque)
    buys = wins = closed = 0
    realized = 0.0
    for o in fills:
        qty, px = float(o.filled_qty), float(o.filled_avg_price)
        if str(val(o.side)).lower() == "buy":
            buys += 1
            lots[o.symbol].append([qty, px])
            continue
        remaining, pnl = qty, 0.0
        while remaining > 1e-9 and lots[o.symbol]:
            lot = lots[o.symbol][0]
            take = min(remaining, lot[0])
            pnl += (px - lot[1]) * take
            lot[0] -= take
            remaining -= take
            if lot[0] <= 1e-9:
                lots[o.symbol].popleft()
        closed += 1
        realized += pnl
        wins += pnl > 0
    return {"buys": buys, "closed": closed, "wins": wins, "realized": realized}


# --- Load data ------------------------------------------------------------
try:
    acct = broker.account()
except Exception as exc:
    st.error(f"Could not reach Alpaca: {exc}")
    if "unauthorized" in str(exc).lower():
        key, secret = config.API_KEY, config.SECRET_KEY
        st.info(f"Login check (keys are not shown): mode {'PAPER' if config.PAPER else 'LIVE'}. "
                f"API key is {len(key)} characters and starts with '{key[:2]}'. "
                f"Secret is {len(secret)} characters and starts with '{secret[:2]}'. "
                "Compare these with the same check in the GitHub run log. "
                "If they differ, the Streamlit secrets are wrong or the app wasn't rebooted.")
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
try:
    stats = trade_stats()
except Exception:
    stats = {"buys": 0, "closed": 0, "wins": 0, "realized": 0.0}

open_pl = sum(float(p.unrealized_pl) for p in pos.values()) if pos else 0.0
day_pl = acct["equity"] - acct["last_equity"]
all_time = stats["realized"] + open_pl
win_rate = f"{stats['wins'] / stats['closed'] * 100:.0f}%" if stats["closed"] else "-"
since_start = (acct["equity"] - start_equity) if start_equity else None

# --- Top bar --------------------------------------------------------------
state_cls, state_txt = ("stop", "Stopped") if paused else ("run", "Running")
market_txt = ""
if clock is not None:
    market_txt = " · US market open" if clock.is_open else " · US market closed"
st.markdown(f"""<div class="topbar">
<div class="brand"><div class="logo">A</div>AURA AI</div>
<div class="status"><span class="dot {state_cls}"></span>{state_txt}{html.escape(market_txt)}</div>
</div>""", unsafe_allow_html=True)

if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))

tab_trade, tab_activity, tab_account = st.tabs(["Trade", "Activity", "Account"])

# ============================ TRADE TAB ====================================
with tab_trade:
    paper_label = "Paper balance" if config.PAPER else "Account balance"
    st.markdown(f"""<div class="chips">
<div class="chip"><span>{paper_label}</span><b>${acct['equity']:,.0f}</b></div>
<div class="chip"><span>Cash</span><b>${acct['cash']:,.0f}</b></div>
<div class="chip"><span>Open trades</span><b>{len(pos)}</b></div>
</div>""", unsafe_allow_html=True)

    demo_on, real_on = ("on", "") if config.PAPER else ("", "on")
    real_txt = "REAL MODE 🔒" if config.PAPER else "REAL MODE"
    st.markdown(f"""<div class="modes">
<div class="mode {demo_on}">DEMO MODE</div>
<div class="mode {real_on}">{real_txt}</div>
</div>""", unsafe_allow_html=True)

    bal_label = "Your paper balance" if config.PAPER else "Your account balance"
    st.markdown(f"""<div class="balance">
<div class="lbl">{bal_label}</div>
<div class="amt">${acct['equity']:,.2f}</div>
<div class="stats">
<div class="stat"><span>All-time profit</span><b>{signed_money(all_time)}</b></div>
<div class="stat"><span>Trades</span><b>{stats['buys']}</b></div>
<div class="stat"><span>Win rate</span><b>{win_rate}</b></div>
</div>
</div>""", unsafe_allow_html=True)

    if max_trades > 0 and start_ts:
        try:
            used = broker.buys_since(start_ts)
        except Exception:
            used = 0
        remaining = max(0, max_trades - used)
        st.markdown(f'<div class="panel"><b>{used}</b> of <b>{max_trades}</b> trades taken · '
                    f'<b>{remaining}</b> remaining'
                    + (f' · since start {signed_money(since_start)}' if since_start is not None else '')
                    + '</div>', unsafe_allow_html=True)
        st.progress(min(1.0, used / max_trades))

    if not GH_READY:
        st.warning("Start/Stop needs GH_TOKEN and GH_REPO in the app secrets.")
    elif settings_error:
        st.warning(f"Could not read bot settings from GitHub: {settings_error}")

    with st.expander("Trade settings", expanded=not max_trades):
        popular = ["EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD",
                   "EUR/GBP", "EUR/JPY", "GBP/JPY", "AUD/JPY", "XAU/USD",
                   "BTC/USD", "ETH/USD", "SOL/USD", "DOGE/USD", "LTC/USD", "AVAX/USD", "LINK/USD",
                   "AAPL", "MSFT", "NVDA", "TSLA", "AMZN", "GOOGL", "META", "AMD", "NFLX",
                   "DIS", "SPY", "QQQ"]
        options = sorted(set(popular) | set(config.SYMBOLS) | set(active_symbols))
        chosen = st.multiselect("Crypto pairs or stocks to trade", options, default=active_symbols)
        extra = st.text_input("Add other pairs or tickers (comma separated)",
                              placeholder="e.g. XRP/USD, COST")
        trade_limit = st.number_input("Number of trades to take, then stop buying",
                                      min_value=1, max_value=50, value=max_trades or 5, step=1)

    col_start, col_stop = st.columns(2)
    start_clicked = col_start.button("▶ Start Trading", key="start_btn", type="primary",
                                     disabled=not GH_READY)
    stop_clicked = col_stop.button("■ Stop", key="stop_btn", disabled=not GH_READY)
    st.markdown(f'<div class="note" style="text-align:center">Watching: '
                f'{html.escape(", ".join(active_symbols))} · {config.STOP_LOSS_PCT:.0%} stop loss · '
                f'{config.TAKE_PROFIT_PCT:.0%} take profit<br>Crypto is scanned every hour, '
                f'24/7. Stocks only while the US market is open.</div>', unsafe_allow_html=True)

    if start_clicked:
        extras = [t.strip().upper() for t in extra.split(",") if t.strip()]
        bad = [t for t in extras if not re.fullmatch(r"[A-Z.]{1,6}(/[A-Z]{3})?", t)]
        symbols = list(dict.fromkeys(chosen + [t for t in extras if t not in bad]))
        if bad:
            st.error(f"Not valid tickers: {', '.join(bad)}")
        elif not symbols:
            st.error("Choose at least one pair or stock.")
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

# =========================== ACTIVITY TAB ==================================
with tab_activity:
    section("Open trades and profit preview")
    if pos:
        rows = []
        for s, p in pos.items():
            qty = float(p.qty)
            cost = qty * float(p.avg_entry_price)
            rows.append({
                "Asset": html.escape(s),
                "Qty": f"{qty:g}",
                "Bought at": f"{float(p.avg_entry_price):,.2f}",
                "Now $": pl(float(p.unrealized_pl)),
                "Now %": pl(float(p.unrealized_plpc) * 100, pct=True),
                "If target hit": pl(cost * config.TAKE_PROFIT_PCT),
                "If stop hit": pl(-cost * config.STOP_LOSS_PCT),
            })
        render_table(pd.DataFrame(rows))
    else:
        st.markdown('<div class="panel note">No open trades right now.</div>', unsafe_allow_html=True)

    section("Recent orders (Lagos time)")
    try:
        orders = broker.client().get_orders(GetOrdersRequest(status=QueryOrderStatus.ALL, limit=30))
        if orders:
            render_table(pd.DataFrame([{
                "Time": o.submitted_at.astimezone(LAGOS).strftime("%d %b %H:%M") if o.submitted_at else "",
                "Asset": html.escape(str(o.symbol)),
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

# ============================ ACCOUNT TAB ==================================
with tab_account:
    section("Profit summary")
    st.markdown(f"""<div class="panel">Closed trades: <b>{stats['closed']}</b> ·
Winners: <b>{stats['wins']}</b> · Win rate: <b>{win_rate}</b><br>
Realized profit: {signed_money(stats['realized'])} · Open trades: {signed_money(open_pl)}<br>
Today: {signed_money(day_pl)}</div>""", unsafe_allow_html=True)
    st.markdown('<div class="note">Based on your last 500 closed orders at Alpaca. '
                'A few weeks of results prove very little, so keep paper trading for months.</div>',
                unsafe_allow_html=True)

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

    if GH_READY and st.button("Scan now", key="scan_now", type="primary", disabled=paused):
        if gh_scan_now():
            st.success("Scan requested. Check back in a minute.")
        else:
            st.error("Could not request a scan. Check the GH_TOKEN Actions permission.")
    st.button("Refresh", key="refresh", type="primary")
