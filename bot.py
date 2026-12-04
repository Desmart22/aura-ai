"""AURA AI - main trading loop (stocks, ETFs and crypto pairs like BTC/USD).

Run:   python bot.py          (loops forever)
       python bot.py --once   (one scan, then exit - good for testing)
"""
import argparse
import sys
import time

import broker
import config
import data
import risk
import signals
import store
import strategy

MODE = "PAPER" if config.PAPER else "LIVE"
MIN_CRYPTO_ORDER_USD = 10.0   # Alpaca's minimum crypto order size


def say(level, msg):
    print(f"[{MODE}] {level}: {msg}", flush=True)
    store.log_event(level, msg)


def crypto_exit_reason(pos):
    """Crypto has no bracket orders, so the bot enforces stop loss / take profit itself."""
    entry = float(pos.avg_entry_price)
    price = float(pos.current_price)
    if price <= entry * (1 - config.STOP_LOSS_PCT):
        return "stop loss hit"
    if price >= entry * (1 + config.TAKE_PROFIT_PCT):
        return "take profit hit"
    return None


def scan_once():
    if store.is_paused():
        say("INFO", "Bot is paused from the dashboard - skipping scan")
        return

    if config.SIGNAL_ONLY:
        signals.scan()
        return

    has_crypto = any(broker.is_crypto(s) for s in config.SYMBOLS)
    has_stocks = any(not broker.is_crypto(s) for s in config.SYMBOLS)
    stocks_open = broker.market_open() if has_stocks else False

    if not has_crypto and not stocks_open:
        say("INFO", "Market is closed - skipping scan")
        return
    if has_stocks and not stocks_open:
        say("INFO", "US stock market is closed - skipping stocks, scanning crypto only")

    acct = broker.account()
    store.log_equity(acct["equity"])

    if risk.daily_loss_breached(acct["equity"], acct["last_equity"]):
        say("WARN", "Daily loss limit hit - trading halted for today")
        return

    held = broker.positions()

    # Trade limit set from the dashboard (0 = unlimited). Exits still run when reached.
    buys_left = None
    if config.MAX_TRADES > 0:
        buys_left = config.MAX_TRADES - broker.buys_since(config.START_TS)
        if buys_left <= 0:
            say("INFO", f"Trade limit of {config.MAX_TRADES} reached - no new buys")

    for symbol in config.SYMBOLS:
        if data.is_forex(symbol):
            say("INFO", f"{symbol}: forex is signals-only (Alpaca can't trade forex) - skipped")
            continue
        crypto = broker.is_crypto(symbol)
        if not crypto and not stocks_open:
            continue
        key = broker.norm(symbol)
        try:
            pos = held.get(key)

            if crypto and pos is not None:
                reason = crypto_exit_reason(pos)
                if reason:
                    broker.close(symbol)
                    store.log_trade(symbol, "SELL", float(pos.qty), float(pos.current_price),
                                    reason, MODE)
                    held.pop(key, None)
                    say("TRADE", f"Closed {symbol}: {reason}")
                    continue

            df = data.get_history(symbol, interval="1d")
            sig = strategy.get_signal(df)
            say("INFO", f"{symbol}: {sig.action} ({sig.reason}) @ {sig.price:.2f}")

            if sig.action == "SELL" and pos is not None:
                broker.close(symbol)
                store.log_trade(symbol, "SELL", float(pos.qty), sig.price, sig.reason, MODE)
                held.pop(key, None)
                say("TRADE", f"Closed {symbol}")

            elif sig.action == "BUY" and key not in held:
                if buys_left is not None and buys_left <= 0:
                    continue
                if len(held) >= config.MAX_OPEN_POSITIONS:
                    say("INFO", f"Skip {symbol}: max open positions reached")
                    continue

                if crypto:
                    cash_limit = min(acct["buying_power"], acct["cash"])
                    qty = risk.position_size(acct["equity"], cash_limit, sig.price, fractional=True)
                    if qty <= 0 or qty * sig.price < MIN_CRYPTO_ORDER_USD:
                        say("INFO", f"Skip {symbol}: order would be under ${MIN_CRYPTO_ORDER_USD:.0f}")
                        continue
                    broker.buy_crypto(symbol, qty, sig.price)
                    note = "stop/target watched by the bot each scan"
                else:
                    qty = risk.position_size(acct["equity"], acct["buying_power"], sig.price)
                    if qty < 1:
                        say("INFO", f"Skip {symbol}: position size rounds to 0 shares")
                        continue
                    broker.buy_with_bracket(symbol, qty, sig.price)
                    note = "stop/target attached"

                store.log_trade(symbol, "BUY", qty, sig.price, sig.reason, MODE)
                held[key] = None  # count it toward the position limit this scan
                if buys_left is not None:
                    buys_left -= 1
                say("TRADE", f"Bought {qty} {symbol} ({note})")
        except Exception as exc:  # one bad symbol must not kill the bot
            say("ERROR", f"{symbol}: {exc}")


def print_auth_help():
    """Safe diagnostics for 'unauthorized': shows lengths and prefixes, never the keys."""
    key, secret = config.API_KEY, config.SECRET_KEY
    print("--- Alpaca login check (keys are NOT shown) ---", flush=True)
    print(f"Mode: {MODE}", flush=True)
    print(f"API key: {len(key)} characters, starts with '{key[:2]}'", flush=True)
    print(f"Secret key: {len(secret)} characters, starts with '{secret[:2]}'", flush=True)
    if not key or not secret:
        print("A key is EMPTY: the GitHub secret name or value is missing.", flush=True)
    if config.PAPER and key and not key.startswith("PK"):
        print("Paper mode needs an API key that starts with PK. This one doesn't.", flush=True)
    if secret.startswith("PK"):
        print("The secret starts with PK: key and secret look SWAPPED.", flush=True)
    if any(c in key + secret for c in " \t\r\n\"'“”"):
        print("A key contains a space or quotation mark: re-paste it without them.", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="scan once and exit")
    args = parser.parse_args()

    store.init()

    if not config.SIGNAL_ONLY and not config.PAPER and not config.CONFIRM_LIVE:
        print("LIVE mode requested but AURA_CONFIRM_LIVE is not set to YES in .env. "
              "Refusing to start.")
        sys.exit(1)

    say("INFO", f"AURA AI started in {'SIGNAL' if config.SIGNAL_ONLY else MODE} mode, symbols: {', '.join(config.SYMBOLS)}")
    failed = False
    while True:
        try:
            scan_once()
        except Exception as exc:
            failed = True
            say("ERROR", f"Scan failed: {exc}")
            if "unauthorized" in str(exc).lower():
                print_auth_help()
        if args.once:
            break
        time.sleep(config.LOOP_SECONDS)
    if args.once and failed:
        sys.exit(1)  # shows a red X on GitHub instead of a misleading green check


if __name__ == "__main__":
    main()
