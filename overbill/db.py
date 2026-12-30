from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS properties (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    city TEXT,
    rentable_sf INTEGER,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS leases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    tenant TEXT NOT NULL,
    suite TEXT,
    sf INTEGER NOT NULL,
    pro_rata_billed REAL,
    cap_pct REAL,
    cap_type TEXT DEFAULT 'none',
    base_year INTEGER,
    mgmt_fee_pct REAL,
    exclusions TEXT DEFAULT '[]',
    lease_ref TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS statements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    year INTEGER NOT NULL,
    source TEXT,
    total_expenses REAL,
    billed_share_note TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS line_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    statement_id INTEGER NOT NULL REFERENCES statements(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    amount REAL NOT NULL,
    note TEXT
);
CREATE TABLE IF NOT EXISTS billings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    statement_id INTEGER NOT NULL REFERENCES statements(id) ON DELETE CASCADE,
    lease_id INTEGER NOT NULL REFERENCES leases(id) ON DELETE CASCADE,
    share_billed REAL,
    amount_billed REAL,
    UNIQUE(statement_id, lease_id)
);
CREATE TABLE IF NOT EXISTS audits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    billing_id INTEGER NOT NULL REFERENCES billings(id) ON DELETE CASCADE,
    year INTEGER,
    expected_amount REAL,
    billed_amount REAL,
    overcharge REAL,
    findings TEXT DEFAULT '[]',
    status TEXT DEFAULT 'open',
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS letters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    audit_id INTEGER NOT NULL REFERENCES audits(id) ON DELETE CASCADE,
    body TEXT,
    sent_at TEXT,
    response TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, actor TEXT, action TEXT, entity TEXT, detail TEXT
);
CREATE INDEX IF NOT EXISTS idx_leases_prop ON leases(property_id);
CREATE INDEX IF NOT EXISTS idx_audits_status ON audits(status);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path=None):
    p = Path(path or DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def j(v):
    return json.dumps(v, ensure_ascii=False)


def uj(v, default=None):
    if v in (None, ""):
        return default
    try:
        return json.loads(v)
    except (TypeError, ValueError):
        return default
