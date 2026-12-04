"""AURA signal mode: scan the pairs, send BUY / SELL alerts to Telegram. No orders are placed."""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
import data
import strategy

STATE_FILE = Path(config.STATE_PATH)


def _load():
    try:
        return json.loads(STATE_FILE.read_text())
    except Exception:
        return {}


def _save(state):
    STATE_FILE.write_text(json.dumps(state))


def _now():
    return datetime.now(timezone.utc)


def send_telegram(text):
    """Returns True if sent. Without a token it just prints (so you can test for free)."""
    print(text, flush=True)
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_ID:
        print("(Telegram not set up: add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)", flush=True)
        return False
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
    body = urllib.parse.urlencode({"chat_id": config.TELEGRAM_CHAT_ID, "text": text}).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=20) as r:
            return r.status == 200
    except Exception as exc:
        print(f"Telegram send failed: {exc}", flush=True)
        return False


def _levels(price):
    return (price * (1 - config.STOP_LOSS_PCT), price * (1 + config.TAKE_PROFIT_PCT))


def _fmt(p):
    return f"{p:,.2f}" if p >= 1 else f"{p:.6f}"


def _buys_used(state):
    start = config.START_TS
    return sum(1 for t in state.get("buys", []) if not start or t >= start)


def scan():
    state = _load()
    pairs = state.setdefault("pairs", {})
    status_lines = []
    for symbol in config.SYMBOLS:
        try:
            sig = strategy.get_signal(data.get_history(symbol))
        except Exception as exc:
            print(f"{symbol}: could not read data ({exc})", flush=True)
            continue
        price = sig.price
        st = pairs.setdefault(symbol, {"open": False})
        status_lines.append(f"{symbol}: {sig.action} @ {_fmt(price)} ({sig.reason})")

        if st.get("open"):
            entry = st["entry"]
            sl, tp = _levels(entry)
            reason = None
            if price <= sl:
                reason = "STOP LOSS reached"
            elif price >= tp:
                reason = "TAKE PROFIT reached"
            elif sig.action == "SELL":
                reason = "Trend turned down"
            if reason:
                pnl = (price - entry) / entry * 100
                send_telegram(f"AURA SIGNAL: EXIT {symbol}\n{reason}\n"
                              f"Entry {_fmt(entry)} -> now {_fmt(price)} ({pnl:+.1f}%)\n"
                              f"Close this trade.")
                st.update(open=False, closed_at=_now().isoformat())
        elif sig.action == "BUY":
            closed = st.get("closed_at")
            cooling = closed and _now() - datetime.fromisoformat(closed) < timedelta(days=config.CROSS_LOOKBACK)
            if cooling:
                continue
            if config.MAX_TRADES > 0 and _buys_used(state) >= config.MAX_TRADES:
                print(f"Signal limit of {config.MAX_TRADES} reached - no new BUY signals", flush=True)
                continue
            sl, tp = _levels(price)
            send_telegram(f"AURA SIGNAL: BUY {symbol}\nEntry: {_fmt(price)}\n"
                          f"Stop loss: {_fmt(sl)} (-{config.STOP_LOSS_PCT*100:.0f}%)\n"
                          f"Take profit: {_fmt(tp)} (+{config.TAKE_PROFIT_PCT*100:.0f}%)\n"
                          f"Why: {sig.reason}\nRisk only a small part of your money.")
            st.update(open=True, entry=price, opened_at=_now().isoformat())
            state.setdefault("buys", []).append(_now().isoformat().replace("+00:00", "Z"))

    _save(state)
    if config.STATUS_MSG:
        send_telegram("AURA is running. Latest check:\n" + "\n".join(status_lines or ["no data"]))
