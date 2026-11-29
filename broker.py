"""Alpaca wrapper (paper or live depending on AURA_MODE)."""
from datetime import datetime, timezone

from alpaca.trading.client import TradingClient
from alpaca.trading.enums import OrderClass, OrderSide, QueryOrderStatus, TimeInForce
from alpaca.trading.requests import (GetOrdersRequest, MarketOrderRequest,
                                     StopLossRequest, TakeProfitRequest)

import config

_client = None


def client() -> TradingClient:
    global _client
    if _client is None:
        if not config.API_KEY or not config.SECRET_KEY:
            raise RuntimeError("Missing ALPACA_API_KEY / ALPACA_SECRET_KEY in .env")
        _client = TradingClient(config.API_KEY, config.SECRET_KEY, paper=config.PAPER)
    return _client


def account():
    a = client().get_account()
    return {
        "equity": float(a.equity),
        "last_equity": float(a.last_equity),
        "buying_power": float(a.buying_power),
        "cash": float(a.cash),
    }


def is_crypto(symbol: str) -> bool:
    """Crypto pairs are written like BTC/USD."""
    return "/" in symbol


def norm(symbol: str) -> str:
    """Alpaca reports crypto positions as BTCUSD (no slash)."""
    return symbol.replace("/", "")


def positions() -> dict:
    return {p.symbol: p for p in client().get_all_positions()}


def market_open() -> bool:
    return bool(client().get_clock().is_open)


def buy_with_bracket(symbol: str, qty: int, price: float):
    """Market buy with an automatic stop loss and take profit attached."""
    stop = round(price * (1 - config.STOP_LOSS_PCT), 2)
    target = round(price * (1 + config.TAKE_PROFIT_PCT), 2)
    req = MarketOrderRequest(
        symbol=symbol, qty=qty, side=OrderSide.BUY, time_in_force=TimeInForce.DAY,
        order_class=OrderClass.BRACKET,
        take_profit=TakeProfitRequest(limit_price=target),
        stop_loss=StopLossRequest(stop_price=stop),
    )
    return client().submit_order(req)


def buy_crypto(symbol: str, qty: float, price: float):
    """Crypto market buy. Alpaca has no bracket orders for crypto, so the bot itself
    watches the stop loss and take profit on every scan."""
    req = MarketOrderRequest(symbol=symbol, qty=qty, side=OrderSide.BUY,
                             time_in_force=TimeInForce.GTC)
    return client().submit_order(req)


def buys_since(start_iso: str) -> int:
    """How many buy orders were placed since the given ISO time (Start press).
    Cancelled, expired and rejected orders don't count."""
    if not start_iso:
        return 0
    after = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    if after.tzinfo is None:
        after = after.replace(tzinfo=timezone.utc)
    orders = client().get_orders(GetOrdersRequest(
        status=QueryOrderStatus.ALL, after=after, limit=500, side=OrderSide.BUY))
    not_counted = {"canceled", "expired", "rejected"}
    return sum(1 for o in orders
               if str(getattr(o.status, "value", o.status)).lower() not in not_counted)


def close(symbol: str):
    """Cancel open stop/target orders (stocks only), then close the position."""
    if not is_crypto(symbol):
        open_orders = client().get_orders(
            GetOrdersRequest(status=QueryOrderStatus.OPEN, symbols=[symbol]))
        for o in open_orders:
            client().cancel_order_by_id(o.id)
    return client().close_position(norm(symbol))
