"""Position sizing and safety checks."""
import math

import config


def position_size(equity: float, buying_power: float, price: float, fractional: bool = False):
    """Size so that hitting the stop loses about RISK_PER_TRADE_PCT of equity, capped by
    MAX_POSITION_PCT of equity and by available buying power.
    Whole shares for stocks; down to 6 decimals when fractional=True (crypto)."""
    if price <= 0 or equity <= 0:
        return 0.0 if fractional else 0
    risk_dollars = equity * config.RISK_PER_TRADE_PCT
    by_risk = risk_dollars / (price * config.STOP_LOSS_PCT)
    by_cap = (equity * config.MAX_POSITION_PCT) / price
    by_cash = buying_power / price
    qty = min(by_risk, by_cap, by_cash)
    if fractional:
        return max(0.0, math.floor(qty * 1_000_000) / 1_000_000)
    return max(0, math.floor(qty))


def daily_loss_breached(equity: float, last_equity: float) -> bool:
    """True if today's loss exceeds the kill-switch limit."""
    if last_equity <= 0:
        return False
    return (equity - last_equity) / last_equity <= -config.MAX_DAILY_LOSS_PCT
