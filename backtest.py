"""Test the strategy on past data BEFORE risking anything.

Run: python backtest.py            (uses symbols from .env)
     python backtest.py AAPL TSLA  (pick your own)

Assumes: enter at next day's open, exit on stop / target / exit signal,
whole account invested per trade, no fees or slippage. Real results will be worse.
"""
import sys

import numpy as np

import config
import data
import strategy


def backtest(df):
    d = strategy.add_indicators(df).reset_index(drop=True)
    equity, curve = 1.0, []
    in_pos, entry_px, trades, wins = False, 0.0, 0, 0

    for i in range(len(d) - 1):
        row, nxt = d.iloc[i], d.iloc[i + 1]
        if not in_pos:
            if bool(row["entry"]):
                in_pos, entry_px = True, float(nxt["Open"])
        else:
            stop = entry_px * (1 - config.STOP_LOSS_PCT)
            target = entry_px * (1 + config.TAKE_PROFIT_PCT)
            exit_px = None
            if row["Low"] <= stop:
                exit_px = stop
            elif row["High"] >= target:
                exit_px = target
            elif bool(row["exit"]):
                exit_px = float(row["Close"])
            if exit_px is not None:
                ret = exit_px / entry_px - 1
                equity *= 1 + ret
                trades += 1
                wins += ret > 0
                in_pos = False
        curve.append(equity)

    curve = np.array(curve) if curve else np.array([1.0])
    drawdown = (curve / np.maximum.accumulate(curve) - 1).min()
    buy_hold = float(df["Close"].iloc[-1] / df["Close"].iloc[0] - 1)
    return {
        "return": equity - 1, "buy_hold": buy_hold, "trades": trades,
        "win_rate": (wins / trades) if trades else 0.0, "max_drawdown": float(drawdown),
    }


def main():
    symbols = [s.upper() for s in sys.argv[1:]] or config.SYMBOLS
    print(f"{'Symbol':8}{'Strategy':>10}{'Buy&Hold':>10}{'Trades':>8}{'Win%':>7}{'MaxDD':>8}")
    for sym in symbols:
        try:
            r = backtest(data.get_history(sym, period="5y", interval="1d"))
            print(f"{sym:8}{r['return']:>9.1%}{r['buy_hold']:>10.1%}{r['trades']:>8}"
                  f"{r['win_rate']:>7.0%}{r['max_drawdown']:>8.1%}")
        except Exception as exc:
            print(f"{sym:8}error: {exc}")


if __name__ == "__main__":
    main()
