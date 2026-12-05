"""Base SQLite de démonstration : CRM (clients, commandes, paiements, historique) et tickets traités par l'agent.

Les dates du jeu de données sont stockées en « jours avant aujourd'hui » dans data/seed/*.json, puis converties
en dates réelles à l'initialisation : la démonstration reste cohérente quel que soit le jour d'exécution.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path

from .config import settings

_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS customers (id TEXT PRIMARY KEY, name TEXT, email TEXT UNIQUE, phone TEXT, segment TEXT, city TEXT);
CREATE TABLE IF NOT EXISTS products (sku TEXT PRIMARY KEY, name TEXT, price REAL, category TEXT);
CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, customer_id TEXT, sku TEXT, total REAL, status TEXT,
    ordered_at TEXT, promised_at TEXT, delivered_at TEXT);
CREATE TABLE IF NOT EXISTS payments (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, amount REAL, paid_at TEXT);
CREATE TABLE IF NOT EXISTS history (id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id TEXT, type TEXT, amount REAL,
    date TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS tickets (id TEXT PRIMARY KEY, created_at TEXT, channel TEXT, sender TEXT, customer_id TEXT,
    order_id TEXT, message TEXT, category TEXT, urgency TEXT, action TEXT, amount REAL, requires_human INTEGER,
    escalation_reasons TEXT, status TEXT, reply TEXT, processing_ms REAL, mode TEXT, result TEXT,
    reviewer TEXT, review_note TEXT, reviewed_at TEXT);
"""


def _connect(path: Path | None = None) -> sqlite3.Connection:
    con = sqlite3.connect(path or settings.db_path, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


@contextmanager
def connection():
    con = _connect()
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init_db(reset: bool = False) -> Path:
    """Crée la base et charge les données fictives si elle est vide (ou si reset=True)."""
    with _LOCK:
        settings.db_path.parent.mkdir(parents=True, exist_ok=True)
        if reset and settings.db_path.exists():
            settings.db_path.unlink()
        with connection() as con:
            con.executescript(SCHEMA)
            if con.execute("SELECT COUNT(*) FROM customers").fetchone()[0]:
                return settings.db_path
            seed = settings.data_dir / "seed"
            load = lambda n: json.loads((seed / f"{n}.json").read_text(encoding="utf-8"))
            today = settings.today()
            d = lambda days: None if days is None else (today - timedelta(days=days)).isoformat()
            con.executemany("INSERT INTO customers VALUES (:id,:name,:email,:phone,:segment,:city)", load("customers"))
            products = {p["sku"]: p for p in load("products")}
            con.executemany("INSERT INTO products VALUES (:sku,:name,:price,:category)", products.values())
            for o in load("orders"):
                total = products[o["sku"]]["price"]
                con.execute("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?)",
                            (o["id"], o["customer_id"], o["sku"], total, o["status"], d(o["ordered_days_ago"]),
                             d(o["promised_days_ago"]), d(o["delivered_days_ago"])))
                for _ in range(o["payments"]):
                    con.execute("INSERT INTO payments (order_id, amount, paid_at) VALUES (?,?,?)",
                                (o["id"], total, d(o["ordered_days_ago"])))
            for h in load("history"):
                con.execute("INSERT INTO history (customer_id, type, amount, date, note) VALUES (?,?,?,?,?)",
                            (h["customer_id"], h["type"], h["amount"], d(h["days_ago"]), h["note"]))
    return settings.db_path


def _one(sql: str, *args) -> dict | None:
    with connection() as con:
        row = con.execute(sql, args).fetchone()
    return dict(row) if row else None


def _all(sql: str, *args) -> list[dict]:
    with connection() as con:
        return [dict(r) for r in con.execute(sql, args).fetchall()]


# ------------------------------------------------------------------ CRM
def get_customer_by_email(email: str) -> dict | None:
    return _one("SELECT * FROM customers WHERE lower(email) = lower(?)", (email or "").strip())


def get_customer(customer_id: str) -> dict | None:
    return _one("SELECT * FROM customers WHERE id = ?", customer_id)


def get_order(order_id: str) -> dict | None:
    return _one("""SELECT o.*, p.name AS product_name, p.category AS product_category, p.price AS product_price
                   FROM orders o JOIN products p ON p.sku = o.sku WHERE o.id = ?""", (order_id or "").upper())


def list_orders(customer_id: str) -> list[dict]:
    return _all("""SELECT o.*, p.name AS product_name, p.category AS product_category FROM orders o
                   JOIN products p ON p.sku = o.sku WHERE o.customer_id = ? ORDER BY o.ordered_at DESC""", customer_id)


def get_payments(order_id: str) -> list[dict]:
    return _all("SELECT * FROM payments WHERE order_id = ? ORDER BY paid_at", order_id)


def get_history(customer_id: str) -> list[dict]:
    return _all("SELECT * FROM history WHERE customer_id = ? ORDER BY date DESC", customer_id)


def count_refunds(customer_id: str, days: int = 90) -> int:
    since = (settings.today() - timedelta(days=days)).isoformat()
    row = _one("SELECT COUNT(*) AS n FROM history WHERE customer_id = ? AND type = 'remboursement' AND date >= ?",
               customer_id, since)
    return row["n"] if row else 0


# ------------------------------------------------------------------ Tickets
def save_ticket(t: dict) -> str:
    with connection() as con:
        n = con.execute("SELECT COUNT(*) FROM tickets").fetchone()[0] + 1
        tid = t.get("id") or f"TCK-{date.today():%Y%m%d}-{n:04d}"
        cols = ["id", "created_at", "channel", "sender", "customer_id", "order_id", "message", "category", "urgency",
                "action", "amount", "requires_human", "escalation_reasons", "status", "reply", "processing_ms", "mode",
                "result"]
        row = {**{c: None for c in cols}, **t, "id": tid, "created_at": datetime.now().isoformat(timespec="seconds")}
        con.execute(f"INSERT OR REPLACE INTO tickets ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    [row[c] for c in cols])
    return tid


def list_tickets(status: str | None = None, limit: int = 200) -> list[dict]:
    if status:
        return _all("SELECT * FROM tickets WHERE status = ? ORDER BY created_at DESC LIMIT ?", status, limit)
    return _all("SELECT * FROM tickets ORDER BY created_at DESC LIMIT ?", limit)


def get_ticket(ticket_id: str) -> dict | None:
    return _one("SELECT * FROM tickets WHERE id = ?", ticket_id)


def review_ticket(ticket_id: str, approve: bool, reviewer: str, note: str = "", reply: str | None = None) -> dict | None:
    """Décision du superviseur (Human-in-the-Loop) : validation ou rejet de la proposition de l'agent."""
    status = "valide" if approve else "rejete"
    with connection() as con:
        con.execute("""UPDATE tickets SET status = ?, reviewer = ?, review_note = ?, reviewed_at = ?,
                       reply = COALESCE(?, reply) WHERE id = ?""",
                    (status, reviewer, note, datetime.now().isoformat(timespec="seconds"), reply, ticket_id))
    return get_ticket(ticket_id)
