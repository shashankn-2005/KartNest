"""Create the database, load synthetic data, ingest documents into the vector store, run detection.
Usage: python -m app.seed"""
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import db, incidents, nlp, rag
from .config import DB_PATH, ROOT

SEED_DIR = ROOT / "data" / "seed"


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 100_000).hex()


def main(reset=True):
    if reset:
        for suffix in ("", "-wal", "-shm"):
            Path(DB_PATH + suffix).unlink(missing_ok=True)
    db.init_db()
    now = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_seed_data.py"), "--out", str(SEED_DIR),
                    "--now", now.strftime("%Y-%m-%dT%H:%M:%S")], check=True, stdout=subprocess.DEVNULL)
    load = lambda n: json.loads((SEED_DIR / n).read_text())

    db.executemany("INSERT INTO users VALUES(?,?,?,?,?)",
                   [(u["username"], hash_pw(u["password"], (s := secrets.token_hex(8))), s, u["role"], u["name"]) for u in load("users.json")])
    db.executemany("INSERT INTO customers VALUES(?,?,?)", [(c["customer_id"], c["name"], c["email"]) for c in load("customers.json")])
    db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?,?,?,?,?)",
                   [(o["order_id"], o["customer_id"], o["category"], json.dumps(o["items"]), o["price"], o["payment_status"],
                     o["delivery_status"], o["placed_at"], o["delivery_date"], o["warranty_end_date"]) for o in load("orders.json")])
    db.executemany("INSERT INTO deployments VALUES(?,?,?,?,?)",
                   [(d["deployment_id"], d["service"], d["version"], d["deployed_at"], d["owner"]) for d in load("deployments.json")])
    db.executemany("INSERT OR IGNORE INTO metrics VALUES(?,?,?,?,?)",
                   [(m["service"], m["timestamp"], m["error_rate_pct"], m["latency_ms"], m["requests"]) for m in load("metrics.json")])
    db.executemany("INSERT OR IGNORE INTO heartbeats VALUES(?,?,?)",
                   [(h["service"], h["timestamp"], h["status"]) for h in load("heartbeats.json")])

    rows = []
    for t in load("tickets.json"):
        c = nlp.classify(t["text"])
        created = db.parse_ts(t["created_at"])
        closed = t["status"] == "closed"
        rows.append((t["ticket_id"], t["customer_id"], t["channel"], t["text"], t["order_id"], t["created_at"], t["status"],
                     t["assigned_agent"], c["intent"], c["urgency"], c["sentiment"], c["confidence"], c["priority"], c["manual_queue"],
                     db.iso(created + timedelta(minutes=30)) if closed else None,
                     db.iso(created + timedelta(minutes=300)) if closed else None, None, None, 0, None))
    db.executemany("INSERT INTO tickets VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)

    db.set_config("demo_now", db.iso(now))
    db.set_config("clock_mode", "frozen")
    stats = rag.ingest_all()
    result = incidents.run_all()
    db.audit("system", "seed_complete", "", {"rag": stats, "detection": result})
    print(f"Seeded. RAG: {stats}. Detection: {result}")


if __name__ == "__main__":
    main()
