"""AURA AI - main trading loop.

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


def say(level, msg):
    print(f"[{MODE}] {level}: {msg}", flush=True)
    store.log_event(level, msg)


def scan_once():
    if store.is_paused():
        say("INFO", "Bot is paused from the dashboard - skipping scan")
        return

    if not broker.market_open():
        say("INFO", "Market is closed - skipping scan")
        return

    acct = broker.account()
    store.log_equity(acct["equity"])

    if risk.daily_loss_breached(acct["equity"], acct["last_equity"]):
        say("WARN", "Daily loss limit hit - trading halted for today")
        return

    held = broker.positions()

    # Trade limit set from the dashboard (0 = unlimited). Sells still run when reached.
    buys_left = None
    if config.MAX_TRADES > 0:
        buys_left = config.MAX_TRADES - broker.buys_since(config.START_TS)
        if buys_left <= 0:
            say("INFO", f"Trade limit of {config.MAX_TRADES} reached - no new buys")

    for symbol in config.SYMBOLS:
        try:
            df = data.get_history(symbol)
            sig = strategy.get_signal(df)
            say("INFO", f"{symbol}: {sig.action} ({sig.reason}) @ {sig.price:.2f}")

            if sig.action == "SELL" and symbol in held:
                broker.close(symbol)
                store.log_trade(symbol, "SELL", float(held[symbol].qty), sig.price, sig.reason, MODE)
                say("TRADE", f"Closed {symbol}")

            elif sig.action == "BUY" and symbol not in held:
                if buys_left is not None and buys_left <= 0:
                    continue
                if len(held) >= config.MAX_OPEN_POSITIONS:
                    say("INFO", f"Skip {symbol}: max open positions reached")
                    continue
                qty = risk.position_size(acct["equity"], acct["buying_power"], sig.price)
                if qty < 1:
                    say("INFO", f"Skip {symbol}: position size rounds to 0 shares")
                    continue
                broker.buy_with_bracket(symbol, qty, sig.price)
                store.log_trade(symbol, "BUY", qty, sig.price, sig.reason, MODE)
                held[symbol] = None  # count it toward the position limit this scan
                if buys_left is not None:
                    buys_left -= 1
                say("TRADE", f"Bought {qty} {symbol} with stop/target attached")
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
