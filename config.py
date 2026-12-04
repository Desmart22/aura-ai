"""AURA AI - all settings live here (values come from your .env file or GitHub variables)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass


def _env(name, default=""):
    """Environment value, treating an empty string the same as 'not set'."""
    value = os.getenv(name)
    return default if value is None or value.strip() == "" else value.strip()


def _float(name, default):
    return float(_env(name, default))


def _int(name, default):
    return int(_env(name, default))


# --- Broker ---------------------------------------------------------------
API_KEY = _env("ALPACA_API_KEY")
SECRET_KEY = _env("ALPACA_SECRET_KEY")
PAPER = _env("AURA_MODE", "paper").lower() != "live"
CONFIRM_LIVE = _env("AURA_CONFIRM_LIVE") == "YES"

# --- Universe -------------------------------------------------------------
SYMBOLS = [s.strip().upper()
           for s in _env("AURA_SYMBOLS", "BTC/USD,ETH/USD").split(",")
           if s.strip()]

# --- Signal mode (no orders; alerts go to Telegram) ----------------------
SIGNAL_ONLY = _env("AURA_SIGNAL_ONLY", "true").lower() != "false"
TELEGRAM_TOKEN = _env("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _env("TELEGRAM_CHAT_ID")
STATUS_MSG = _env("AURA_STATUS_MSG").lower() == "true"   # send a status message every run

# --- Trade limit (set from the dashboard) ---------------------------------
MAX_TRADES = _int("AURA_MAX_TRADES", 0)   # 0 = no limit
START_TS = _env("AURA_START_TS")          # ISO time of the last "Start" press

# --- Strategy (moving-average crossover + RSI filter) ---------------------
FAST_MA = _int("AURA_FAST_MA", 20)
SLOW_MA = _int("AURA_SLOW_MA", 50)
RSI_PERIOD = _int("AURA_RSI_PERIOD", 14)
RSI_MAX = _float("AURA_RSI_MAX", 70)          # don't buy when overheated
CROSS_LOOKBACK = _int("AURA_CROSS_LOOKBACK", 3)  # bars after a cross we still accept

# --- Risk management ------------------------------------------------------
# Timeframe of the candles: "1d" (daily swing), "15m" or "5m" (short term)
TIMEFRAME = _env("AURA_TIMEFRAME", "1d").lower()
if TIMEFRAME not in ("1d", "15m", "5m"):
    TIMEFRAME = "1d"
INTERVAL_MINUTES = {"1d": 1440, "15m": 15, "5m": 5}[TIMEFRAME]
# (stop loss, take profit) that suit each timeframe: short candles move less
TF_DEFAULTS = {"1d": (0.05, 0.10), "15m": (0.005, 0.010), "5m": (0.003, 0.006)}
STOP_LOSS_PCT = _float("AURA_STOP_LOSS_PCT", TF_DEFAULTS[TIMEFRAME][0])
TAKE_PROFIT_PCT = _float("AURA_TAKE_PROFIT_PCT", TF_DEFAULTS[TIMEFRAME][1])
RISK_PER_TRADE_PCT = _float("AURA_RISK_PER_TRADE_PCT", 0.01)   # of equity
MAX_POSITION_PCT = _float("AURA_MAX_POSITION_PCT", 0.20)       # of equity
MAX_OPEN_POSITIONS = _int("AURA_MAX_OPEN_POSITIONS", 3)
MAX_DAILY_LOSS_PCT = _float("AURA_MAX_DAILY_LOSS_PCT", 0.03)   # kill switch

# --- Runtime --------------------------------------------------------------
LOOP_SECONDS = _int("AURA_LOOP_SECONDS", 3600)
STATE_PATH = str(Path(__file__).parent / "aura_state.json")
DB_PATH = str(Path(__file__).parent / "aura.db")
HISTORY_PERIOD = "2y"
