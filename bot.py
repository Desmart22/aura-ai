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

            df = data.get_history(symbol)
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="scan once and exit")
    args = parser.parse_args()

    store.init()

    if not config.PAPER and not config.CONFIRM_LIVE:
        print("LIVE mode requested but AURA_CONFIRM_LIVE is not set to YES in .env. "
              "Refusing to start.")
        sys.exit(1)

    say("INFO", f"AURA AI started in {MODE} mode, symbols: {', '.join(config.SYMBOLS)}")
    while True:
        try:
            scan_once()
        except Exception as exc:
            say("ERROR", f"Scan failed: {exc}")
        if args.once:
            break
        time.sleep(config.LOOP_SECONDS)


if __name__ == "__main__":
    main()
