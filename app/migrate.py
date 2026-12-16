"""Versioned database migrations.

Each file in db/migrations/ is named NNN_short_name.sql (001_, 002_, ...) and is applied once, in order, inside its own
transaction. The table schema_migrations remembers which ones ran. The app applies pending migrations at start-up,
and you can run them by hand:

    python -m app.migrate status      # what is applied / pending
    python -m app.migrate up          # apply anything pending

Rules: never edit a migration that has already been applied (its checksum is verified), add a new one instead,
and write it so it is safe on existing data. db/schema.sql must be updated to match (a test checks this).
"""
import hashlib
import re
import sys
from datetime import datetime, timezone

from .config import ROOT

MIGRATIONS_DIR = ROOT / "db" / "migrations"
_NAME = re.compile(r"^(\d{3})_([a-z0-9_]+)\.sql$")
BOOKKEEPING = "CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, name TEXT, checksum TEXT, applied_at TEXT)"


class MigrationError(Exception):
    pass


def available(folder=None):
    """[(version, name, path, checksum)] sorted by version. Rejects bad names, duplicates and gaps."""
    found = []
    for p in sorted((folder or MIGRATIONS_DIR).glob("*.sql")):
        m = _NAME.match(p.name)
        if not m:
            raise MigrationError(f"'{p.name}' is not named like 001_short_name.sql")
        found.append((int(m.group(1)), m.group(2), p, hashlib.sha256(p.read_bytes()).hexdigest()))
    versions = [f[0] for f in found]
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError(f"Migration numbers must be 1, 2, 3, ... with no gaps or repeats (found {versions}).")
    return found


def applied(conn):
    conn.execute(BOOKKEEPING)
    return {r[0]: (r[1], r[2]) for r in conn.execute("SELECT version, name, checksum FROM schema_migrations")}


def status(conn, folder=None):
    done = applied(conn)
    return [{"version": v, "name": n, "state": "applied" if v in done else "pending"} for v, n, _, _ in available(folder)]


def apply_pending(conn, folder=None):
    """Apply every pending migration in order. Returns the list of versions applied. Raises MigrationError on a problem."""
    done = applied(conn)
    migrations = available(folder)
    for v, n, _, checksum in migrations:                       # an applied migration must not have been edited since
        if v in done and done[v][1] != checksum:
            raise MigrationError(f"Migration {v:03d}_{n} was changed after it was applied. Do not edit applied migrations; add a new one.")
    ran = []
    for v, n, path, checksum in migrations:
        if v in done:
            continue
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        script = ("BEGIN;\n" + path.read_text(encoding="utf-8") + "\n"
                  f"INSERT INTO schema_migrations(version,name,checksum,applied_at) VALUES({v},'{n}','{checksum}','{stamp}');\nCOMMIT;")
        try:
            conn.executescript(script)
        except Exception as e:
            if conn.in_transaction:
                conn.rollback()
            raise MigrationError(f"Migration {v:03d}_{n} failed and was rolled back: {e}") from e
        ran.append(v)
    return ran


def main(argv):
    from . import db                      # imported here because db.py imports this module
    cmd = argv[0] if argv else "status"
    if cmd not in ("status", "up"):
        print(__doc__)
        return 2
    from contextlib import closing
    with closing(db.connect()) as c:
        if cmd == "up":
            ran = apply_pending(c)
            c.commit()
            print("Applied:", ", ".join(f"{v:03d}" for v in ran) if ran else "nothing to do, already up to date.")
        for s in status(c):
            print(f"  {s['version']:03d}_{s['name']:<28} {s['state']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
