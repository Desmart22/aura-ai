"""Past results of AURA's own rules on a pair's recent candles (a quick back-test)."""
import strategy


def winrate(df, side, sl_pct, tp_pct):
    """Replay the rules over df. Returns (wins, trades).
    A trade ends at its stop loss, its take profit, or when the trend turns against it.
    If a candle touches both levels, it counts as a loss (the cautious choice)."""
    d = strategy.add_indicators(df)
    long = side == "BUY"
    entry_flag = (d["entry"] if long else d["short_entry"]).tolist()
    exit_flag = (d["exit"] if long else d["short_exit"]).tolist()
    close, high, low = d["Close"].tolist(), d["High"].tolist(), d["Low"].tolist()
    wins = trades = 0
    in_trade = False
    entry = sl = tp = 0.0
    for i in range(len(close)):
        if in_trade:
            hit_sl = low[i] <= sl if long else high[i] >= sl
            hit_tp = high[i] >= tp if long else low[i] <= tp
            if hit_sl:
                trades += 1
                in_trade = False
            elif hit_tp:
                trades += 1
                wins += 1
                in_trade = False
            elif exit_flag[i]:
                trades += 1
                wins += (close[i] > entry) if long else (close[i] < entry)
                in_trade = False
            continue
        if entry_flag[i]:
            in_trade = True
            entry = close[i]
            sl = entry * (1 - sl_pct) if long else entry * (1 + sl_pct)
            tp = entry * (1 + tp_pct) if long else entry * (1 - tp_pct)
    return int(wins), trades


def describe(wins, trades):
    if trades == 0:
        return "no past trades to compare"
    note = "" if trades >= 20 else " (small sample, not reliable)"
    return f"{wins} of {trades} past trades won ({wins / trades:.0%}){note}"
