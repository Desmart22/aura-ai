"""Market data from Yahoo Finance (free, via yfinance)."""
import pandas as pd
import yfinance as yf

import config


def get_history(symbol, period=None, interval="1d"):
    yahoo_symbol = symbol.replace("/", "-")  # crypto: BTC/USD (Alpaca) -> BTC-USD (Yahoo)
    df = yf.download(yahoo_symbol, period=period or config.HISTORY_PERIOD, interval=interval,
                     auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise RuntimeError(f"No data returned for {symbol}")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return df[["Open", "High", "Low", "Close", "Volume"]].dropna()
