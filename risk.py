"""Position sizing and safety checks."""
import math

import config


def position_size(equity: float, buying_power: float, price: float) -> int:
    """Whole shares so that hitting the stop loses about RISK_PER_TRADE_PCT of equity,
    capped by MAX_POSITION_PCT of equity and by available buying power."""
    if price <= 0 or equity <= 0:
        return 0
    risk_dollars = equity * config.RISK_PER_TRADE_PCT
    by_risk = risk_dollars / (price * config.STOP_LOSS_PCT)
    by_cap = (equity * config.MAX_POSITION_PCT) / price
    by_cash = buying_power / price
    return max(0, math.floor(min(by_risk, by_cap, by_cash)))


def daily_loss_breached(equity: float, last_equity: float) -> bool:
    """True if today's loss exceeds the kill-switch limit."""
    if last_equity <= 0:
        return False
    return (equity - last_equity) / last_equity <= -config.MAX_DAILY_LOSS_PCT
