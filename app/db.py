"""SQLite persistence + small helpers (no ORM, to keep the code easy to read)."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .config import DB_PATH, DEFAULT_CONFIG

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw_hash TEXT, salt TEXT, role TEXT, name TEXT);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, username TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS customers(customer_id TEXT PRIMARY KEY, name TEXT, email TEXT);
CREATE TABLE IF NOT EXISTS orders(order_id TEXT PRIMARY KEY, customer_id TEXT, category TEXT, items TEXT,
  price REAL, payment_status TEXT, delivery_status TEXT, placed_at TEXT, delivery_date TEXT, warranty_end_date TEXT);
CREATE TABLE IF NOT EXISTS refunds(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, ticket_id TEXT,
  amount REAL, status TEXT, created_at TEXT);
CREATE TABLE IF NOT EXISTS tickets(ticket_id TEXT PRIMARY KEY, customer_id TEXT, channel TEXT, text TEXT,
  order_id TEXT, created_at TEXT, status TEXT, assigned_agent TEXT, intent TEXT, urgency TEXT, sentiment TEXT,
  confidence REAL, priority TEXT, manual_queue INTEGER DEFAULT 0, first_response_at TEXT, resolved_at TEXT,
  incident_id INTEGER, deployment_id TEXT, unlinked INTEGER DEFAULT 0, link_evidence TEXT);
CREATE INDEX IF NOT EXISTS ix_tickets_order ON tickets(order_id);
CREATE INDEX IF NOT EXISTS ix_tickets_intent ON tickets(intent, created_at);
CREATE TABLE IF NOT EXISTS deployments(deployment_id TEXT PRIMARY KEY, service TEXT, version TEXT, deployed_at TEXT, owner TEXT);
CREATE TABLE IF NOT EXISTS metrics(service TEXT, timestamp TEXT, error_rate_pct REAL, latency_ms REAL, requests INTEGER,
  PRIMARY KEY(service, timestamp));
CREATE TABLE IF NOT EXISTS heartbeats(service TEXT, timestamp TEXT, status TEXT, PRIMARY KEY(service, timestamp));
CREATE TABLE IF NOT EXISTS incidents(incident_id INTEGER PRIMARY KEY AUTOINCREMENT, service TEXT, issue TEXT,
  status TEXT, started_at TEXT, detected_at TEXT, deployment_id TEXT, alert_count INTEGER DEFAULT 1, evidence TEXT,
  summary TEXT, holding_message TEXT, message_status TEXT, resolved_note TEXT, resolved_at TEXT, resolved_by TEXT);
CREATE TABLE IF NOT EXISTS recommendations(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT, created_at TEXT,
  created_by TEXT, payload TEXT);
CREATE TABLE IF NOT EXISTS replies(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT, body TEXT, draft_body TEXT,
  sent_by TEXT, sent_at TEXT);
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, ticket_id TEXT, amount REAL,
  status TEXT, requested_by TEXT, requested_at TEXT, decided_by TEXT, decided_at TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, actor TEXT, action TEXT, ref TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY, value TEXT);
"""


def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db():
    with closing(connect()) as c:
        c.executescript(SCHEMA)
        c.commit()


def query(sql, args=(), one=False):
    with closing(connect()) as c:
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
    if one:
        return rows[0] if rows else None
    return rows


def execute(sql, args=()):
    with closing(connect()) as c:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid


def executemany(sql, rows):
    with closing(connect()) as c:
        c.executemany(sql, rows)
        c.commit()


# ---------- time ----------
def parse_ts(s):
    if isinstance(s, datetime):
        d = s
    else:
        s = str(s).strip()
        if not s:
            raise ValueError("empty timestamp")
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).replace(microsecond=0)


def iso(d):
    return d.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- config + clock ----------
def get_config():
    cfg = dict(DEFAULT_CONFIG)
    for r in query("SELECT key, value FROM config"):
        try:
            cfg[r["key"]] = json.loads(r["value"])
        except Exception:
            pass
    return cfg


def set_config(key, value):
    execute("INSERT INTO config(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)))


def now():
    """Frozen demo clock (so seeded heartbeats never look stale) or real UTC time."""
    cfg = get_config()
    if cfg.get("clock_mode") == "frozen" and cfg.get("demo_now"):
        return parse_ts(cfg["demo_now"])
    return datetime.now(timezone.utc).replace(microsecond=0)


def audit(actor, action, ref="", detail=None):
    execute("INSERT INTO audit(ts,actor,action,ref,detail) VALUES(?,?,?,?,?)",
            (iso(now()), actor, action, str(ref), json.dumps(detail, default=str) if detail is not None else None))
