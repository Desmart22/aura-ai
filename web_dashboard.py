"""AURA AI signal center (blue theme, password protected).

Streamlit Community Cloud main file: web_dashboard.py
App secrets needed:
  DASHBOARD_PASSWORD
  GH_TOKEN (GitHub token: Actions + Variables read/write), GH_REPO ("owner/repo")  <- for Start/Stop
The "Scan market" button works without any broker or GitHub keys.
"""
import hmac
import html
import os
import re
from datetime import datetime, timedelta, timezone

import pandas as pd
import requests
import streamlit as st

import config
import data
import stats
import strategy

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
.hero { position:relative; overflow:hidden; border-radius:22px; padding:18px 20px;
        background:linear-gradient(145deg,#0f2a6e 0%,#0a1b4a 100%);
        border:1px solid rgba(90,162,255,.35); margin-bottom:14px; }
.hero:after { content:""; position:absolute; right:-40px; top:-40px; width:190px; height:190px;
        border-radius:50%; background:radial-gradient(circle,rgba(90,162,255,.45),transparent 70%); }
.hero .lbl { color:var(--muted); font-size:.85rem; position:relative; z-index:1; }
.hero .big { font-size:1.6rem; font-weight:800; margin:2px 0 10px; position:relative; z-index:1; }
.counts { display:grid; grid-template-columns:1fr 1fr 1fr; gap:10px; position:relative; z-index:1; }
.counts span { display:block; color:var(--muted); font-size:.72rem; }
.counts b { font-size:1.1rem; }
.panel { background:rgba(15,37,87,.75); border:1px solid rgba(90,162,255,.30);
         border-radius:16px; padding:13px 16px; margin-bottom:10px; color:var(--text); }
.sig { background:rgba(15,37,87,.75); border:1px solid rgba(90,162,255,.30);
       border-radius:16px; padding:13px 16px; margin-bottom:10px; }
.sig.buy { border-color:rgba(47,211,138,.7); box-shadow:0 0 18px rgba(47,211,138,.18); }
.sig.sell { border-color:rgba(255,93,108,.7); box-shadow:0 0 18px rgba(255,93,108,.18); }
.sig .row { display:flex; justify-content:space-between; align-items:center; }
.sig .pair { font-weight:800; font-size:1.05rem; }
.badge { padding:4px 12px; border-radius:999px; font-weight:800; font-size:.8rem; letter-spacing:1px; }
.badge.buy { background:rgba(47,211,138,.2); color:var(--good); }
.badge.sell { background:rgba(255,93,108,.2); color:var(--bad); }
.badge.wait { background:rgba(143,168,216,.18); color:var(--muted); }
.sig .price { color:var(--muted); font-size:.85rem; margin:2px 0 6px; }
.levels { display:grid; grid-template-columns:1fr 1fr 1fr; gap:8px; margin-top:8px; }
.levels div { background:rgba(255,255,255,.05); border-radius:10px; padding:7px 9px; }
.levels span { display:block; color:var(--muted); font-size:.68rem; }
.levels b { font-size:.9rem; }
.why { color:var(--muted); font-size:.78rem; margin-top:8px; }
.section { color:var(--blue2); font-weight:700; letter-spacing:1px; font-size:.78rem;
           text-transform:uppercase; margin:18px 0 8px; }
.stButton > button { background:linear-gradient(90deg,#2f7bff,#5aa2ff) !important; color:#fff !important;
        border:0 !important; border-radius:14px !important; font-weight:800 !important;
        padding:.85rem 1rem !important; width:100%; font-size:1rem !important;
        box-shadow:0 8px 24px rgba(47,123,255,.4) !important; }
.stButton { width:100% !important; }
.st-key-scan_btn button { min-height:3.6rem; font-size:1.1rem !important; }
[data-testid="stHorizontalBlock"] { flex-wrap:nowrap !important; gap:10px !important; }
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"],
[data-testid="stHorizontalBlock"] > [data-testid="column"] { min-width:0 !important;
        width:auto !important; flex:1 1 0 !important; }
.st-key-start_btn, .st-key-stop_btn { width:100% !important; max-width:100% !important; }
.st-key-start_btn button, .st-key-stop_btn button { width:100% !important; min-height:3.2rem;
        justify-content:center; }
.st-key-start_btn button { background:linear-gradient(90deg,#12a05f,#2fd38a) !important;
        color:#03241a !important; border:0 !important;
        box-shadow:0 8px 24px rgba(47,211,138,.35) !important; }
.st-key-stop_btn button, .st-key-stop_btn [data-testid="stBaseButton-secondary"] {
        background:linear-gradient(90deg,#d62f41,#ff5d6c) !important; color:#fff !important;
        border:0 !important; box-shadow:0 8px 24px rgba(255,93,108,.35) !important; }
button[data-baseweb="tab"] { color:var(--muted); }
button[data-baseweb="tab"][aria-selected="true"] { color:#fff; }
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

# --- GitHub variables (Start / Stop of the Telegram alerts) ----------------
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


# --- Signal scanning (runs right here in the app) --------------------------
def fmt(p: float) -> str:
    return f"{p:,.2f}" if p >= 1 else f"{p:.5f}"


TF_LABELS = {"5m": "5 min", "15m": "15 min", "1h": "1 hour", "1d": "1 day"}


def levels(price: float, side: str, tf: str):
    sl, tp = config.TF_DEFAULTS[tf]
    if side == "SELL":
        return price * (1 + sl), price * (1 - tp)
    return price * (1 - sl), price * (1 + tp)


@st.cache_data(ttl=300, show_spinner=False)
def analyse(symbol: str, tf: str) -> dict:
    """One pair -> signal. Forex gets BUY and SELL; crypto and stocks get BUY only."""
    df = data.get_history(symbol, interval=tf)
    last = strategy.add_indicators(df).iloc[-1]
    price = float(last["Close"])
    up = bool(last["fast"] > last["slow"])
    rsi = float(last["rsi"])
    long_sig = strategy.get_signal(df)
    action, reason = "WAIT", ""
    if long_sig.action == "BUY":
        action, reason = "BUY", long_sig.reason
    elif data.is_forex(symbol) and strategy.get_short_signal(df).action == "SELL":
        action, reason = "SELL", strategy.get_short_signal(df).reason
    else:
        reason = ("Uptrend, but the entry moment has passed" if up
                  else "Downtrend, no buy setup" + ("" if data.is_forex(symbol) else
                                                    " (this pair gives BUY signals only)"))
    side = "SELL" if action == "SELL" else "BUY"
    sl_pct, tp_pct = config.TF_DEFAULTS[tf]
    past = stats.describe(*stats.winrate(df, side, sl_pct, tp_pct))
    out = {"symbol": symbol, "action": action, "past": past, "price": price, "rsi": rsi,
           "trend": "Up" if up else "Down", "reason": reason}
    if action in ("BUY", "SELL"):
        out["sl"], out["tp"] = levels(price, action, tf)
    return out


def scan(symbols, tf):
    results, errors = [], []
    for s in symbols:
        try:
            results.append(analyse(s, tf))
        except Exception as exc:
            errors.append(f"{s}: {exc}")
    order = {"BUY": 0, "SELL": 0, "WAIT": 1}
    results.sort(key=lambda r: order[r["action"]])
    return results, errors


def section(title: str) -> None:
    st.markdown(f'<div class="section">{html.escape(title)}</div>', unsafe_allow_html=True)


def signal_card(r: dict) -> str:
    cls = r["action"].lower()
    levels_html = ""
    if "sl" in r:
        levels_html = (f'<div class="levels"><div><span>Entry</span><b>{fmt(r["price"])}</b></div>'
                       f'<div><span>Stop loss</span><b>{fmt(r["sl"])}</b></div>'
                       f'<div><span>Take profit</span><b>{fmt(r["tp"])}</b></div></div>')
    return (f'<div class="sig {cls}"><div class="row"><span class="pair">{html.escape(r["symbol"])}</span>'
            f'<span class="badge {cls}">{r["action"]}</span></div>'
            f'<div class="price">Price {fmt(r["price"])} · Trend {r["trend"]} · RSI {r["rsi"]:.0f}</div>'
            f'{levels_html}<div class="why">{html.escape(r["reason"])}</div>'
            f'<div class="why">Past {"sell" if r["action"] == "SELL" else "buy"} setups on this '
            f'pair: {html.escape(r["past"])}</div></div>')


# --- Settings from GitHub ---------------------------------------------------
settings, settings_error = {}, ""
if GH_READY:
    try:
        settings = gh_vars()
    except Exception as exc:
        settings_error = str(exc)

paused = settings.get("AURA_PAUSED", "false") == "true"
active_symbols = [s for s in settings.get("AURA_SYMBOLS", "").split(",") if s] or config.SYMBOLS
try:
    max_signals = int(settings.get("AURA_MAX_TRADES", "0") or 0)
except ValueError:
    max_signals = 0

# --- Top bar ----------------------------------------------------------------
state_cls, state_txt = ("stop", "Alerts paused") if paused else ("run", "Alerts running")
if not GH_READY:
    state_cls, state_txt = "stop", "Scan only"
st.markdown(f"""<div class="topbar">
<div class="brand"><div class="logo">A</div>AURA AI</div>
<div class="status"><span class="dot {state_cls}"></span>{state_txt}</div>
</div>""", unsafe_allow_html=True)

if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"))

tab_signals, tab_alerts = st.tabs(["Signals", "Alerts & pairs"])

options_base = ["EUR/USD", "GBP/USD", "USD/JPY", "AUD/USD", "USD/CAD", "USD/CHF", "NZD/USD",
                "EUR/GBP", "EUR/JPY", "GBP/JPY", "AUD/JPY", "XAU/USD",
                "BTC/USD", "ETH/USD", "SOL/USD", "DOGE/USD", "LTC/USD", "AVAX/USD", "LINK/USD",
                "XRP/USD", "ADA/USD"]
options = sorted(set(options_base) | set(config.SYMBOLS) | set(active_symbols))

# ============================ SIGNALS TAB ==================================
with tab_signals:
    pairs_now = st.multiselect("Pairs to scan", options, default=active_symbols, key="scan_pairs")
    scan_tf = st.radio("Timeframe", list(TF_LABELS), index=1, horizontal=True,
                       format_func=lambda k: TF_LABELS[k], key="scan_tf")
    if st.button("🔍 Scan market", key="scan_btn", type="primary"):
        if not pairs_now:
            st.error("Choose at least one pair.")
        else:
            analyse.clear()  # always fresh data when you press the button
            with st.spinner("Scanning the market..."):
                res, errs = scan(pairs_now, scan_tf)
            st.session_state["scan"] = {"results": res, "errors": errs,
                                        "at": datetime.now(LAGOS).strftime("%d %b %H:%M"),
                                        "tf": scan_tf}

    scan_state = st.session_state.get("scan")
    if not scan_state:
        st.markdown('<div class="panel note">Tap <b>Scan market</b> to check every pair for a '
                    'BUY or SELL signal right now.</div>', unsafe_allow_html=True)
    else:
        res = scan_state["results"]
        buys = sum(r["action"] == "BUY" for r in res)
        sells = sum(r["action"] == "SELL" for r in res)
        waits = len(res) - buys - sells
        headline = "Signals found" if buys + sells else "No signals right now"
        st.markdown(f"""<div class="hero"><div class="lbl">Last scan {scan_state['at']} (Lagos time) · {TF_LABELS[scan_state['tf']]} chart</div>
<div class="big">{headline}</div>
<div class="counts"><div><span>Buy</span><b class="good" style="color:#2fd38a">{buys}</b></div>
<div><span>Sell</span><b style="color:#ff5d6c">{sells}</b></div>
<div><span>Waiting</span><b>{waits}</b></div></div></div>""", unsafe_allow_html=True)
        for r in res:
            st.markdown(signal_card(r), unsafe_allow_html=True)
        for e in scan_state["errors"]:
            st.warning(f"Could not read {e}")
        st.markdown(
            f'<div class="note">Stop loss {config.TF_DEFAULTS[scan_state["tf"]][0]:.1%} · take profit '
            f'{config.TF_DEFAULTS[scan_state["tf"]][1]:.1%}. Signals use finished {scan_state["tf"]} '
            'candles (trend crossover + RSI). '
            'They are not guarantees and can lose. Never risk money you need.</div>',
            unsafe_allow_html=True)

# ============================ ALERTS TAB ===================================
with tab_alerts:
    st.markdown('<div class="panel note">Telegram alerts run on their own, every 15 minutes, even '
                'when your phone is off. Choose the pairs, then press Start. Stop pauses the alerts.'
                '</div>', unsafe_allow_html=True)
    if not GH_READY:
        st.warning("Start/Stop needs GH_TOKEN and GH_REPO in the app secrets.")
    elif settings_error:
        st.warning(f"Could not read alert settings from GitHub: {settings_error}")

    chosen = st.multiselect("Pairs for Telegram alerts", options, default=active_symbols,
                            key="alert_pairs")
    extra = st.text_input("Add other pairs (comma separated)", placeholder="e.g. XRP/USD, EUR/CAD")
    saved_tf = settings.get("AURA_TIMEFRAME", "15m")
    alert_tf = st.radio("Alert timeframe", list(TF_LABELS),
                        index=list(TF_LABELS).index(saved_tf) if saved_tf in TF_LABELS else 1,
                        horizontal=True, format_func=lambda k: TF_LABELS[k], key="alert_tf")
    limit = st.number_input("Stop sending new signals after (0 = never stop)",
                            min_value=0, max_value=100, value=max_signals, step=1)

    col_start, col_stop = st.columns(2)
    start_clicked = col_start.button("▶ Start alerts", key="start_btn", type="primary",
                                     disabled=not GH_READY)
    stop_clicked = col_stop.button("■ Stop", key="stop_btn", disabled=not GH_READY)
    st.markdown(f'<div class="note" style="text-align:center">Alerting on: '
                f'{html.escape(", ".join(active_symbols))} · {TF_LABELS.get(saved_tf, saved_tf)} chart</div>',
                unsafe_allow_html=True)

    if start_clicked:
        extras = [t.strip().upper() for t in extra.split(",") if t.strip()]
        bad = [t for t in extras if not re.fullmatch(r"[A-Z.]{1,6}(/[A-Z]{3})?", t)]
        symbols = list(dict.fromkeys(chosen + [t for t in extras if t not in bad]))
        if bad:
            st.error(f"Not valid pairs: {', '.join(bad)}")
        elif not symbols:
            st.error("Choose at least one pair.")
        else:
            try:
                gh_set("AURA_SYMBOLS", ",".join(symbols))
                gh_set("AURA_MAX_TRADES", int(limit))
                gh_set("AURA_START_TS", datetime.now(timezone.utc).isoformat(timespec="seconds"))
                gh_set("AURA_TIMEFRAME", alert_tf)
                gh_set("AURA_SIGNAL_ONLY", "true")
                gh_set("AURA_PAUSED", "false")
                st.session_state["flash"] = f"Alerts started for: {', '.join(symbols)}."
                st.rerun()
            except Exception as exc:
                st.error(f"Could not start: {exc}")

    if stop_clicked:
        try:
            gh_set("AURA_PAUSED", "true")
            st.session_state["flash"] = "Alerts paused. You can still use Scan market here."
            st.rerun()
        except Exception as exc:
            st.error(f"Could not stop: {exc}")
