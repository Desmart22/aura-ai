"""AURA AI - all settings live here (values come from your .env file)."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass


def _float(name, default):
    return float(os.getenv(name, default))


def _int(name, default):
    return int(os.getenv(name, default))


# --- Broker ---------------------------------------------------------------
API_KEY = os.getenv("ALPACA_API_KEY", "")
SECRET_KEY = os.getenv("ALPACA_SECRET_KEY", "")
PAPER = os.getenv("AURA_MODE", "paper").strip().lower() != "live"
CONFIRM_LIVE = os.getenv("AURA_CONFIRM_LIVE", "").strip() == "YES"

# --- Universe -------------------------------------------------------------
SYMBOLS = [s.strip().upper()
           for s in os.getenv("AURA_SYMBOLS", "AAPL,MSFT,SPY,NVDA,QQQ").split(",")
           if s.strip()]

# --- Strategy (moving-average crossover + RSI filter) ---------------------
FAST_MA = _int("AURA_FAST_MA", 20)
SLOW_MA = _int("AURA_SLOW_MA", 50)
RSI_PERIOD = _int("AURA_RSI_PERIOD", 14)
RSI_MAX = _float("AURA_RSI_MAX", 70)          # don't buy when overheated
CROSS_LOOKBACK = _int("AURA_CROSS_LOOKBACK", 3)  # bars after a cross we still accept

# --- Risk management ------------------------------------------------------
STOP_LOSS_PCT = _float("AURA_STOP_LOSS_PCT", 0.05)
TAKE_PROFIT_PCT = _float("AURA_TAKE_PROFIT_PCT", 0.10)
RISK_PER_TRADE_PCT = _float("AURA_RISK_PER_TRADE_PCT", 0.01)   # of equity
MAX_POSITION_PCT = _float("AURA_MAX_POSITION_PCT", 0.20)       # of equity
MAX_OPEN_POSITIONS = _int("AURA_MAX_OPEN_POSITIONS", 3)
MAX_DAILY_LOSS_PCT = _float("AURA_MAX_DAILY_LOSS_PCT", 0.03)   # kill switch

# --- Runtime --------------------------------------------------------------
LOOP_SECONDS = _int("AURA_LOOP_SECONDS", 3600)
DB_PATH = str(Path(__file__).parent / "aura.db")
HISTORY_PERIOD = "2y"
