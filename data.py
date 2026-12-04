"""Market data from Yahoo Finance (free, via yfinance)."""
import pandas as pd
import yfinance as yf

import config


CRYPTO_BASES = {"BTC", "ETH", "SOL", "DOGE", "LTC", "AVAX", "LINK", "XRP", "ADA", "BNB",
                "DOT", "MATIC", "BCH", "TRX", "SHIB", "UNI", "ATOM", "XLM"}


def is_forex(symbol):
    """EUR/USD style pairs (3 letters / 3 letters) that are not crypto."""
    if "/" not in symbol:
        return False
    base, quote = symbol.split("/", 1)
    return base not in CRYPTO_BASES and len(base) == 3 and len(quote) == 3


def yahoo_name(symbol):
    if is_forex(symbol):
        return symbol.replace("/", "") + "=X"        # EUR/USD -> EURUSD=X
    return symbol.replace("/", "-")                  # BTC/USD -> BTC-USD


def get_history(symbol, period=None, interval=None):
    interval = interval or config.TIMEFRAME
    intraday = interval != "1d"
    if period is None:
        period = "30d" if intraday else config.HISTORY_PERIOD
    df = yf.download(yahoo_name(symbol), period=period, interval=interval,
                     auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise RuntimeError(f"No data returned for {symbol}")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
    if intraday:
        df = df.iloc[:-1]  # the newest candle is still forming, use finished candles only
        if df.empty:
            raise RuntimeError(f"No finished {interval} candles for {symbol}")
        last = df.index[-1]
        last = last.tz_localize("UTC") if last.tzinfo is None else last
        if pd.Timestamp.now(tz="UTC") - last > pd.Timedelta(minutes=90):
            raise RuntimeError("market closed or no fresh data")
    return df
