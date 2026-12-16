"""db/schema.sql (the readable reference) and db/migrations/ (what really builds the database) must agree,
and the migration runner must be safe: ordered, repeatable, checksum-protected and all-or-nothing."""
import shutil
import sqlite3

import pytest

from app import migrate
from app.config import ROOT


def structure(conn):
    """Tables with their columns, plus indexes with their columns. Ignores row data and the order of definitions."""
    out = {}
    for (t,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        cols = [tuple(r[1:6]) for r in conn.execute(f"PRAGMA table_info({t})")]
        idx = sorted((r[1], tuple(i[2] for i in conn.execute(f"PRAGMA index_info({r[1]})")))
                     for r in conn.execute(f"PRAGMA index_list({t})") if not r[1].startswith("sqlite_autoindex"))
        out[t] = {"columns": cols, "indexes": idx}
    return out


def migrated(folder=None):
    c = sqlite3.connect(":memory:")
    migrate.apply_pending(c, folder)
    return c


def test_migrations_build_exactly_what_schema_sql_describes():
    ref = sqlite3.connect(":memory:")
    ref.executescript((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
    assert structure(migrated()) == structure(ref)


def test_every_table_is_in_schema_sql_and_documented():
    doc = (ROOT / "docs" / "database.md").read_text(encoding="utf-8")
    for t in structure(migrated()):
        assert f"`{t}`" in doc, f"table {t} is missing from docs/database.md"


def test_apply_is_repeatable_and_reports_status():
    c = migrated()
    assert migrate.apply_pending(c) == []                                   # second run does nothing
    assert [s["state"] for s in migrate.status(c)] == ["applied"] * len(migrate.available())


def test_database_created_before_migrations_existed_is_adopted_not_broken():
    """A data/app.db made by the old init code has the tables but no schema_migrations table."""
    c = sqlite3.connect(":memory:")
    c.executescript(migrate.available()[0][2].read_text(encoding="utf-8"))   # the old, un-versioned schema
    c.execute("INSERT INTO customers VALUES('C1','Asha','a@x.in')")
    c.commit()
    assert migrate.apply_pending(c) == [v[0] for v in migrate.available()]   # all recorded; later ones (indexes, new columns) applied
    assert "analysis_mode" in [r[1] for r in c.execute("PRAGMA table_info(approvals)")]
    assert c.execute("SELECT name FROM customers").fetchone()[0] == "Asha"   # data untouched


def test_edited_migration_is_detected(tmp_path):
    folder = tmp_path / "m"
    shutil.copytree(migrate.MIGRATIONS_DIR, folder)
    c = migrated(folder)
    (folder / "001_initial_schema.sql").write_text("-- sneaky edit\n", encoding="utf-8")
    with pytest.raises(migrate.MigrationError, match="changed after it was applied"):
        migrate.apply_pending(c, folder)


def test_failed_migration_rolls_back_completely(tmp_path):
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "001_ok.sql").write_text("CREATE TABLE a(x INTEGER);", encoding="utf-8")
    (folder / "002_bad.sql").write_text("CREATE TABLE b(y INTEGER); SELECT * FROM table_that_does_not_exist;", encoding="utf-8")
    c = sqlite3.connect(":memory:")
    with pytest.raises(migrate.MigrationError, match="002_bad failed and was rolled back"):
        migrate.apply_pending(c, folder)
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert "a" in tables and "b" not in tables                               # 001 kept, 002 left no trace
    assert [r[0] for r in c.execute("SELECT version FROM schema_migrations")] == [1]


@pytest.mark.parametrize("names", [["001_a.sql", "003_c.sql"], ["002_b.sql"], ["001_a.sql", "001_again.sql"], ["Add Table.sql"]])
def test_bad_numbering_or_names_are_rejected(tmp_path, names):
    for n in names:
        (tmp_path / n).write_text("SELECT 1;", encoding="utf-8")
    with pytest.raises(migrate.MigrationError):
        migrate.available(tmp_path)


def test_the_running_app_database_is_fully_migrated(client, agent_h):
    from app import db
    rows = db.query("SELECT version FROM schema_migrations ORDER BY version")
    assert [r["version"] for r in rows] == [v for v, *_ in migrate.available()]
