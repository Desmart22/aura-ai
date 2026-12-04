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


def _levels(price, side="BUY"):
    if side == "SELL":   # short: stop above, target below
        return (price * (1 + config.STOP_LOSS_PCT), price * (1 - config.TAKE_PROFIT_PCT))
    return (price * (1 - config.STOP_LOSS_PCT), price * (1 + config.TAKE_PROFIT_PCT))


def _fmt(p):
    return f"{p:,.2f}" if p >= 1 else f"{p:.6f}"


def _buys_used(state):
    start = config.START_TS
    return sum(1 for t in state.get("buys", []) if not start or t >= start)


def _signal_for(symbol, df):
    """Forex can go both ways; other pairs only give BUY signals."""
    if data.is_forex(symbol):
        long_sig = strategy.get_signal(df)
        short_sig = strategy.get_short_signal(df)
        return long_sig, short_sig
    return strategy.get_signal(df), None


def scan():
    state = _load()
    pairs = state.setdefault("pairs", {})
    status_lines = []
    for symbol in config.SYMBOLS:
        try:
            long_sig, short_sig = _signal_for(symbol, data.get_history(symbol))
        except Exception as exc:
            print(f"{symbol}: could not read data ({exc})", flush=True)
            continue
        price = long_sig.price
        st = pairs.setdefault(symbol, {"open": False})
        side = st.get("side", "BUY")
        if short_sig is not None and short_sig.action == "SELL":
            shown = short_sig
        elif long_sig.action == "SELL" and short_sig is not None:
            shown = type(long_sig)("HOLD", "downtrend, waiting for a fresh sell setup", price)
        else:
            shown = long_sig
        status_lines.append(f"{symbol}: {shown.action} @ {_fmt(price)} ({shown.reason})")

        if st.get("open"):
            entry = st["entry"]
            sl, tp = _levels(entry, side)
            move = (price - entry) / entry * (1 if side == "BUY" else -1) * 100
            reason = None
            if side == "BUY":
                if price <= sl:
                    reason = "STOP LOSS reached"
                elif price >= tp:
                    reason = "TAKE PROFIT reached"
                elif long_sig.action == "SELL":
                    reason = "Trend turned down"
            else:
                if price >= sl:
                    reason = "STOP LOSS reached"
                elif price <= tp:
                    reason = "TAKE PROFIT reached"
                elif short_sig is not None and short_sig.action == "COVER":
                    reason = "Trend turned up"
            if reason:
                send_telegram(f"AURA SIGNAL: EXIT {side} {symbol}\n{reason}\n"
                              f"Entry {_fmt(entry)} -> now {_fmt(price)} ({move:+.1f}%)\n"
                              f"Close this trade.")
                st.update(open=False, closed_at=_now().isoformat())
            continue

        new_side = None
        if long_sig.action == "BUY":
            new_side, sig = "BUY", long_sig
        elif short_sig is not None and short_sig.action == "SELL":
            new_side, sig = "SELL", short_sig
        if not new_side:
            continue
        closed = st.get("closed_at")
        if closed and _now() - datetime.fromisoformat(closed) < timedelta(minutes=config.CROSS_LOOKBACK * config.INTERVAL_MINUTES):
            continue
        if config.MAX_TRADES > 0 and _buys_used(state) >= config.MAX_TRADES:
            print(f"Signal limit of {config.MAX_TRADES} reached - no new signals", flush=True)
            continue
        sl, tp = _levels(price, new_side)
        sign = "-" if new_side == "BUY" else "+"
        send_telegram(f"AURA SIGNAL: {new_side} {symbol} ({config.TIMEFRAME} chart)\nEntry: {_fmt(price)}\n"
                      f"Stop loss: {_fmt(sl)} ({sign}{config.STOP_LOSS_PCT*100:.0f}%)\n"
                      f"Take profit: {_fmt(tp)} ({'+' if new_side == 'BUY' else '-'}{config.TAKE_PROFIT_PCT*100:.0f}%)\n"
                      f"Why: {sig.reason}\nRisk only a small part of your money.")
        st.update(open=True, side=new_side, entry=price, opened_at=_now().isoformat())
        state.setdefault("buys", []).append(_now().isoformat().replace("+00:00", "Z"))

    _save(state)
    if config.STATUS_MSG:
        send_telegram("AURA is running. Latest check:\n" + "\n".join(status_lines or ["no data"]))
