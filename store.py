"""Tiny SQLite storage shared by the bot and the dashboard."""
import sqlite3
from datetime import datetime, timezone

import pandas as pd

import config


def _conn():
    conn = sqlite3.connect(config.DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init():
    with _conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, symbol TEXT, side TEXT,
            qty REAL, price REAL, reason TEXT, mode TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, level TEXT, message TEXT)""")
        c.execute("""CREATE TABLE IF NOT EXISTS equity (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, equity REAL)""")
        c.execute("CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT)")


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def log_trade(symbol, side, qty, price, reason, mode):
    with _conn() as c:
        c.execute("INSERT INTO trades (ts,symbol,side,qty,price,reason,mode) VALUES (?,?,?,?,?,?,?)",
                  (_now(), symbol, side, qty, price, reason, mode))


def log_event(level, message):
    with _conn() as c:
        c.execute("INSERT INTO events (ts,level,message) VALUES (?,?,?)", (_now(), level, message))


def log_equity(value):
    with _conn() as c:
        c.execute("INSERT INTO equity (ts,equity) VALUES (?,?)", (_now(), float(value)))


def set_state(key, value):
    with _conn() as c:
        c.execute("INSERT INTO state (key,value) VALUES (?,?) "
                  "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, str(value)))


def get_state(key, default=""):
    with _conn() as c:
        row = c.execute("SELECT value FROM state WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def is_paused():
    return get_state("paused", "0") == "1"


def table(name, limit=500):
    with _conn() as c:
        return pd.read_sql_query(f"SELECT * FROM {name} ORDER BY id DESC LIMIT {int(limit)}", c)
