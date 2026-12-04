"""AURA signal mode: scan the pairs, send BUY / SELL alerts to Telegram. No orders are placed."""
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
import data
import stats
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


def tg(method, **params):
    """Call the Telegram Bot API. Returns the parsed reply, or None if not set up / failed."""
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_ID:
        return None
    url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/{method}"
    body = urllib.parse.urlencode(params).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body), timeout=20) as r:
            return json.loads(r.read().decode())
    except Exception as exc:
        print(f"Telegram {method} failed: {exc}", flush=True)
        return None


def send_telegram(text, buttons=None):
    """Returns True if sent. Without a token it just prints (so you can test for free)."""
    print(text, flush=True)
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_ID:
        print("(Telegram not set up: add TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID)", flush=True)
        return False
    params = {"chat_id": config.TELEGRAM_CHAT_ID, "text": text}
    if buttons:
        params["reply_markup"] = json.dumps({"inline_keyboard": [buttons]})
    return bool(tg("sendMessage", **params))


def _answer_buttons(symbol, sid):
    return [{"text": "\u2705 I took it", "callback_data": f"t|{symbol}|{sid}"},
            {"text": "\u23ed Skip", "callback_data": f"s|{symbol}|{sid}"}]


def handle_taps(state):
    """Read button taps from Telegram (taken / skip) and update the signals they belong to."""
    if not config.TELEGRAM_TOKEN or not config.TELEGRAM_CHAT_ID:
        return
    params = {"timeout": 0, "allowed_updates": json.dumps(["callback_query"])}
    if state.get("tg_offset"):
        params["offset"] = state["tg_offset"]
    reply = tg("getUpdates", **params)
    if not reply or not reply.get("ok"):
        return
    pairs = state.setdefault("pairs", {})
    for upd in reply.get("result", []):
        state["tg_offset"] = upd["update_id"] + 1
        cq = upd.get("callback_query") or {}
        if str(cq.get("from", {}).get("id")) != str(config.TELEGRAM_CHAT_ID):
            continue  # only you can press the buttons
        try:
            action, symbol, sid = (cq.get("data") or "").split("|")
        except ValueError:
            continue
        msg = cq.get("message") or {}
        if msg:
            tg("editMessageReplyMarkup", chat_id=msg["chat"]["id"], message_id=msg["message_id"],
               reply_markup=json.dumps({"inline_keyboard": []}))
        tg("answerCallbackQuery", callback_query_id=cq.get("id", ""))
        st = pairs.get(symbol, {})
        if not st.get("open") or str(st.get("sid")) != sid:
            send_telegram(f"{symbol}: that signal has already ended, nothing to do.")
        elif st.get("taken") is not None:
            send_telegram(f"{symbol}: you already answered this one.")
        elif action == "t":
            st["taken"] = True
            send_telegram(f"\u2705 Got it. I'm watching your {st['side']} {symbol} trade and will "
                          "message you when to close it.")
        else:
            st["taken"] = False
            send_telegram(f"\u23ed Skipped {symbol}. I won't send updates for this one.")


def _levels(price, side="BUY"):
    if side == "SELL":   # short: stop above, target below
        return (price * (1 + config.STOP_LOSS_PCT), price * (1 - config.TAKE_PROFIT_PCT))
    return (price * (1 - config.STOP_LOSS_PCT), price * (1 + config.TAKE_PROFIT_PCT))


def _fmt(p):
    return f"{p:,.2f}" if p >= 1 else f"{p:.6f}"


def _lookback():
    return "2 years" if config.TIMEFRAME == "1d" else "30 days"


def _record_line(rec, label="Your trades so far"):
    total = rec["wins"] + rec["losses"]
    if not total:
        return f"{label}: no closed trades yet."
    return f"{label}: {rec['wins']} won, {rec['losses']} lost ({rec['wins'] / total:.0%} win rate)."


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
    handle_taps(state)
    status_lines = []
    for symbol in config.SYMBOLS:
        try:
            df = data.get_history(symbol)
            long_sig, short_sig = _signal_for(symbol, df)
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
            taken = st.get("taken")
            if reason:
                allrec = state.setdefault("all_record", {"wins": 0, "losses": 0})
                allrec["wins" if move > 0 else "losses"] += 1
                if taken is True:
                    rec = state.setdefault("record", {"wins": 0, "losses": 0})
                    rec["wins" if move > 0 else "losses"] += 1
                    send_telegram(f"AURA SIGNAL: EXIT {side} {symbol}\n{reason}\n"
                                  f"Entry {_fmt(entry)} -> now {_fmt(price)} ({move:+.1f}%)\n"
                                  f"Close your trade now.\n{_record_line(rec)}")
                elif taken is None:
                    send_telegram(f"{symbol} signal ended ({reason.lower()}) before you answered. "
                                  "No trade to close.")
                st.update(open=False, closed_at=_now().isoformat())
            elif taken is True and not st.get("half_sent") and move >= config.TAKE_PROFIT_PCT * 50:
                st["half_sent"] = True
                send_telegram(f"{symbol}: your {side} trade is halfway to the take profit "
                              f"({move:+.1f}%). You could move your stop loss to the entry "
                              f"price ({_fmt(entry)}) to protect it.")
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
        past = stats.describe(*stats.winrate(df, new_side, config.STOP_LOSS_PCT,
                                             config.TAKE_PROFIT_PCT))
        sign = "-" if new_side == "BUY" else "+"
        sid = int(_now().timestamp())
        send_telegram(f"AURA SIGNAL: {new_side} {symbol} ({config.TIMEFRAME} chart)\nEntry: {_fmt(price)}\n"
                      f"Stop loss: {_fmt(sl)} ({sign}{config.STOP_LOSS_PCT*100:g}%)\n"
                      f"Take profit: {_fmt(tp)} ({'+' if new_side == 'BUY' else '-'}{config.TAKE_PROFIT_PCT*100:g}%)\n"
                      f"Why: {sig.reason}\nPast results (last {_lookback()}): {past}\nRisk only a small part of your money.\n"
                      "Tap a button so I know whether to follow this trade.",
                      buttons=_answer_buttons(symbol, sid))
        st.update(open=True, side=new_side, entry=price, opened_at=_now().isoformat(),
                  sid=sid, taken=None, half_sent=False)
        state.setdefault("buys", []).append(_now().isoformat().replace("+00:00", "Z"))

    _save(state)
    if config.STATUS_MSG:
        send_telegram("AURA is running. Latest check:\n" + "\n".join(status_lines or ["no data"])
                      + "\n" + _record_line(state.get("record", {"wins": 0, "losses": 0}))
                      + "\n" + _record_line(state.get("all_record", {"wins": 0, "losses": 0}),
                                            "All signals so far"))
