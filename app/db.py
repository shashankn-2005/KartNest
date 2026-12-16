"""SQLite persistence + small helpers (no ORM, to keep the code easy to read).

The schema lives in db/schema.sql (reference) and db/migrations/ (what actually builds it)."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .config import DB_PATH, DEFAULT_CONFIG
from .migrate import apply_pending

def connect():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB_PATH, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db():
    with closing(connect()) as c:
        apply_pending(c)          # builds or upgrades the schema from db/migrations/ (see app/migrate.py)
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
