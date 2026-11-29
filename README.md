# AURA AI - automated trading bot (free to build and run)

AURA scans your chosen stocks, enters trades by itself, attaches a stop loss and
take profit to every order, exits when the trend turns, and shows everything on a
dashboard with a pause button. It uses only free tools: Python, yfinance (data)
and Alpaca (broker, free paper trading).

> **Be realistic:** no bot can guarantee profit. Most retail bots lose money.
> This one ships with a simple, well-known strategy and strict risk limits, but
> that is a starting point, not a money machine. Backtest, paper trade for
> weeks or months, and only then consider real money you can afford to lose.
> This is not financial advice.

## 1. Setup in VS Code

1. Install Python 3.10+ from python.org (tick "Add to PATH").
2. Unzip this folder and open it in VS Code (File > Open Folder).
3. Open a terminal in VS Code (Terminal > New Terminal) and run:

```
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

4. Create a free account at https://alpaca.markets, switch to the **Paper
   Trading** dashboard and generate API keys.
5. Copy `.env.example` to a new file named `.env` and paste in your keys.

## 2. Run it

```
python backtest.py          # test the strategy on 5 years of history
python bot.py --once        # one scan to check everything connects
python bot.py               # run continuously (scans every hour)
streamlit run dashboard.py  # dashboard (open in a second terminal)
```

The bot trades only while the US market is open (Mon-Fri, 9:30-16:00 New York
time, which is 14:30-21:00 in Nigeria). The bot and the dashboard share a small
`aura.db` file, so the **Pause bot** button on the dashboard works.

## 3. How it decides

- **Buy:** fast MA (20) crosses above slow MA (50) in the last 3 days, and RSI is
  under 70.
- **Protect:** every buy carries a 5% stop loss and 10% take profit at Alpaca.
- **Sell:** when the fast MA drops below the slow MA.
- **Sizing:** each trade risks about 1% of equity, max 20% of equity per
  position, max 3 positions open.
- **Kill switch:** if the account is down 3% on the day, trading halts.

All numbers can be changed in `.env` (see `.env.example`).

## 4. Going live (only after months of good paper results)

1. Fund your Alpaca live account and generate **live** keys.
2. In `.env` put the live keys, set `AURA_MODE=live` and `AURA_CONFIRM_LIVE=YES`.
3. Start with a small amount. Watch it daily.

## 5. Withdrawing profit

Profits stay in your Alpaca account. Withdraw them to your bank from the Alpaca
website (Transfers). This project never touches your money directly.

## 6. Free hosting for the dashboard

Push the folder to a private GitHub repo and deploy `dashboard.py` on Streamlit
Community Cloud, adding your keys under "Secrets" as environment variables. Keep
`bot.py` running on your own computer: free hosts sleep when idle and the SQLite
file would not be shared. Never put keys in the repo itself.

## Files

| File | Purpose |
|---|---|
| `bot.py` | Main loop: scan, decide, trade |
| `strategy.py` | Indicators and buy/sell rules |
| `risk.py` | Position sizing and daily loss kill switch |
| `broker.py` | Alpaca orders and account |
| `data.py` | Yahoo Finance data |
| `store.py` | SQLite log of trades, events, equity |
| `backtest.py` | Test on historical data |
| `dashboard.py` | Streamlit website |
| `config.py` | Settings |

## Limits to know about

- Whole shares only (required for bracket orders).
- Uses daily bars and checks hourly, so it is a slow swing strategy, not
  day trading or high-frequency.
- If a stop or target fills while the bot is off, the dashboard still shows the
  true position (it reads from Alpaca), but the trades table only records what
  the bot itself did.
- US stocks and ETFs only. Taxes, fees and pattern-day-trader rules for small
  accounts under $25,000 may apply in your situation; check them first.
