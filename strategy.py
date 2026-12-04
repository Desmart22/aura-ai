"""AURA strategy: trend-following moving-average crossover with an RSI filter.

ENTRY: fast MA crossed above slow MA within the last few bars, fast is still
       above slow, and RSI is below RSI_MAX (not overheated).
EXIT : fast MA falls below slow MA. (Stop loss / take profit are attached to
       the order itself at the broker.)

The backtest and the live bot both use add_indicators(), so what you test is
what you trade.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

import config


@dataclass
class Signal:
    action: str      # "BUY", "SELL" or "HOLD"
    reason: str
    price: float


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["fast"] = d["Close"].rolling(config.FAST_MA).mean()
    d["slow"] = d["Close"].rolling(config.SLOW_MA).mean()

    delta = d["Close"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / config.RSI_PERIOD, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / config.RSI_PERIOD, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    d["rsi"] = 100 - 100 / (1 + rs)

    above = d["fast"] > d["slow"]
    cross_up = (above & ~above.shift(1, fill_value=False)).astype(int)
    recent_cross = cross_up.rolling(config.CROSS_LOOKBACK, min_periods=1).max() > 0

    valid = d["fast"].notna() & d["slow"].notna() & d["rsi"].notna()
    d["entry"] = valid & above & recent_cross & (d["rsi"] < config.RSI_MAX)
    d["exit"] = valid & ~above

    # Mirror image for SELL (short) signals: fast crossed below slow, RSI not oversold.
    cross_dn = (~above & above.shift(1, fill_value=False)).astype(int)
    recent_dn = cross_dn.rolling(config.CROSS_LOOKBACK, min_periods=1).max() > 0
    d["short_entry"] = valid & ~above & recent_dn & (d["rsi"] > 100 - config.RSI_MAX)
    d["short_exit"] = valid & above
    return d


def get_signal(df: pd.DataFrame) -> Signal:
    d = add_indicators(df)
    last = d.iloc[-1]
    price = float(last["Close"])
    if pd.isna(last["fast"]) or pd.isna(last["slow"]) or pd.isna(last["rsi"]):
        return Signal("HOLD", "not enough data for indicators", price)
    if bool(last["entry"]):
        return Signal("BUY", f"MA crossover up, RSI {last['rsi']:.0f}", price)
    if bool(last["exit"]):
        return Signal("SELL", "fast MA below slow MA", price)
    return Signal("HOLD", f"no setup, RSI {last['rsi']:.0f}", price)


def get_short_signal(df: pd.DataFrame) -> Signal:
    """Used for forex signals only: SELL when a fresh downtrend starts, COVER when it ends."""
    d = add_indicators(df)
    last = d.iloc[-1]
    price = float(last["Close"])
    if pd.isna(last["fast"]) or pd.isna(last["slow"]) or pd.isna(last["rsi"]):
        return Signal("HOLD", "not enough data for indicators", price)
    if bool(last["short_entry"]):
        return Signal("SELL", f"MA crossover down, RSI {last['rsi']:.0f}", price)
    if bool(last["short_exit"]):
        return Signal("COVER", "fast MA back above slow MA", price)
    return Signal("HOLD", f"no setup, RSI {last['rsi']:.0f}", price)
