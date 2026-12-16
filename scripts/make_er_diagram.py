"""Draw the database ER diagram from the REAL schema (so it cannot drift): python scripts/make_er_diagram.py

Writes docs/er_diagram.dot, and docs/er_diagram.svg + .png when Graphviz ('dot') is installed.
Also draws the document-search store (ChromaDB): docs/vector_store_diagram.(dot|svg|png).
Columns come from db/migrations/ applied to an empty in-memory database. Relationships are listed below."""
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import migrate  # noqa: E402

# (parent table, parent column, child table, child column, child side is optional?)   -- parent "1" to child "many"
LINKS = [
    ("customers", "customer_id", "orders", "customer_id", False),
    ("customers", "customer_id", "tickets", "customer_id", False),
    ("orders", "order_id", "tickets", "order_id", True),
    ("orders", "order_id", "refunds", "order_id", False),
    ("tickets", "ticket_id", "refunds", "ticket_id", True),
    ("tickets", "ticket_id", "replies", "ticket_id", False),
    ("tickets", "ticket_id", "recommendations", "ticket_id", False),
    ("tickets", "ticket_id", "approvals", "ticket_id", False),
    ("users", "username", "tickets", "assigned_agent", True),
    ("users", "username", "sessions", "username", False),
    ("incidents", "incident_id", "tickets", "incident_id", True),
    ("deployments", "deployment_id", "tickets", "deployment_id", True),
    ("deployments", "deployment_id", "incidents", "deployment_id", True),
]
GROUPS = [   # (title, fill colour, tables)
    ("People and access", "#E8F0FE", ["users", "sessions"]),
    ("Shop data", "#E6F4EA", ["customers", "orders", "refunds"]),
    ("Support tickets", "#FEF3E0", ["tickets", "recommendations", "replies", "approvals"]),
    ("Monitoring and incidents", "#FCE8E6", ["deployments", "incidents", "metrics", "heartbeats"]),
    ("Accountability and settings", "#F1F3F4", ["audit", "config", "schema_migrations"]),
]
HEAD = {"People and access": "#1A73E8", "Shop data": "#188038", "Support tickets": "#E37400",
        "Monitoring and incidents": "#C5221F", "Accountability and settings": "#5F6368"}


def schema():
    c = sqlite3.connect(":memory:")
    migrate.apply_pending(c)
    return {t: [(r[1], r[2] or "", bool(r[5])) for r in c.execute(f"PRAGMA table_info({t})")]
            for (t,) in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}


def node(table, cols, colour, fks):
    rows = []
    for name, typ, pk in cols:
        tag = "PK" if pk else ("FK" if name in fks else "")
        badge = f'<FONT POINT-SIZE="10"><B>{tag}</B></FONT>' if tag else "&nbsp;&nbsp;&nbsp;"      # Graphviz rejects empty tags
        # empty cells at both ends are the "ports" the relationship lines attach to, so lines never cross the text
        rows.append(f'<TR><TD PORT="{name}_l" WIDTH="6"></TD><TD ALIGN="LEFT">{badge}</TD><TD ALIGN="LEFT">{name}</TD>'
                    f'<TD ALIGN="LEFT"><FONT COLOR="#80868B" POINT-SIZE="9">{typ.lower()}</FONT></TD><TD PORT="{name}_r" WIDTH="6"></TD></TR>')
    return (f'  {table} [label=<<TABLE BORDER="1" COLOR="#BDC1C6" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" BGCOLOR="white">'
            f'<TR><TD COLSPAN="5" BGCOLOR="{colour}"><FONT COLOR="white"><B> {table} </B></FONT></TD></TR>{"".join(rows)}</TABLE>>];')


def build():
    s = schema()
    fk_cols = {}
    for _, _, ct, cc, _ in LINKS:
        fk_cols.setdefault(ct, set()).add(cc)
    out = ['digraph KartNest {', '  graph [rankdir=LR, fontname="Helvetica", fontsize=11, nodesep=0.3, ranksep=1.1, pad=0.3, splines=true, newrank=true,'
           ' label="KartNest Support & Incident Copilot: database (SQLite)", labelloc=t, labeljust=l, fontsize=16];',
           '  node [shape=plain, fontname="Helvetica", fontsize=11];',
           '  edge [color="#5F6368", arrowsize=0.8, fontname="Helvetica", fontsize=9];']
    placed = set()
    for title, _fill, tables in GROUPS:
        for t in tables:
            out.append(node(t, s[t], HEAD[title], fk_cols.get(t, set())))
            placed.add(t)
    assert placed == set(s), f"tables missing from GROUPS: {set(s) - placed}"
    for p, pc, c, cc, optional in LINKS:
        out.append(f'  {p}:{pc}_r:e -> {c}:{cc}_l:w [dir=both, arrowtail=tee, arrowhead={"crowodot" if optional else "crow"}];')
    out.append('  note [shape=note, style=filled, fillcolor="#FFFBE6", color="#E0C060", fontsize=10, label="A service is just a name\\n(checkout-service, payment-gateway, order-tracking).\\nmetrics, heartbeats, deployments and incidents\\nall carry it; there is no services table."];')
    out.append('  note -> metrics [style=dotted, arrowhead=none];')
    key = "".join(f'<TR><TD BGCOLOR="{HEAD[t]}" WIDTH="14"></TD><TD ALIGN="LEFT">{t}</TD></TR>' for t, _, _ in GROUPS)
    out.append('  legend [shape=plain, label=<<TABLE BORDER="1" COLOR="#BDC1C6" CELLBORDER="0" CELLSPACING="2" CELLPADDING="3" BGCOLOR="white">'
               '<TR><TD COLSPAN="2" ALIGN="LEFT"><B>How to read this</B></TD></TR>'
               '<TR><TD COLSPAN="2" ALIGN="LEFT"><FONT POINT-SIZE="10">PK = primary key, FK = link to another table.<BR ALIGN="LEFT"/>'
               'A line is one-to-many: the single end is the parent,<BR ALIGN="LEFT"/>the forked end is the child. A circle means the link is optional.<BR ALIGN="LEFT"/>'
               'Links are rules in the code, not database constraints, so a bad<BR ALIGN="LEFT"/>import (unknown order id) can be kept and flagged.<BR ALIGN="LEFT"/>'
               'audit.ref holds a ticket id or an incident id (not drawn).</FONT></TD></TR>' + key + '</TABLE>>];')
    out.append('}')
    return "\n".join(out)


def vector_dot():
    """How documents become searchable (ChromaDB). Plain language on purpose."""
    box = lambda title, body, colour: (f'<TABLE BORDER="1" COLOR="#BDC1C6" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" BGCOLOR="white">'
                                       f'<TR><TD BGCOLOR="{colour}" ALIGN="LEFT"><FONT COLOR="white"><B>{title}</B></FONT></TD></TR>'
                                       f'<TR><TD ALIGN="LEFT"><FONT POINT-SIZE="10">{body}</FONT></TD></TR></TABLE>')
    n = lambda name, title, body, colour="#1A73E8": f'  {name} [shape=plain, label=<{box(title, body, colour)}>];'
    return "\n".join([
        'digraph KartNestSearch {',
        '  graph [rankdir=LR, fontname="Helvetica", nodesep=0.5, ranksep=0.55, pad=0.3, labelloc=t, labeljust=l, fontsize=16,'
        ' label="How the handbook and runbooks become searchable (ChromaDB)"];',
        '  node [fontname="Helvetica", fontsize=11]; edge [color="#5F6368", arrowsize=0.8, fontname="Helvetica", fontsize=9];',
        n("files", "1. Documents in docs/", "support_policy_handbook.md<BR ALIGN=\"LEFT\"/>runbooks_and_past_incidents.md<BR ALIGN=\"LEFT\"/>"
          "(.docx, .pdf and .txt also work)", "#188038"),
        n("extract", "2. Read the text", "app/extract.py turns every format<BR ALIGN=\"LEFT\"/>into plain text with section headings", "#188038"),
        n("split", "3. Split by section", "One chunk per numbered section.<BR ALIGN=\"LEFT\"/>Each chunk gets a label such as<BR ALIGN=\"LEFT\"/>KN-SUP-HB-001 \u00a73.2, used as the citation", "#E37400"),
        n("embed", "4. Turn text into numbers", "The embedder gives each chunk a list of numbers<BR ALIGN=\"LEFT\"/>that captures its meaning:<BR ALIGN=\"LEFT\"/>"
          "SBERT MiniLM = 384 numbers (default)<BR ALIGN=\"LEFT\"/>hashing fallback = 512 numbers (weaker, works offline)", "#E37400"),
        n("store", "5. ChromaDB store  (data/chroma)", "Collection: kartnest_sbert_all_minilm_l6_v2<BR ALIGN=\"LEFT\"/>Similarity: cosine<BR ALIGN=\"LEFT\"/>"
          "One record per chunk:<BR ALIGN=\"LEFT\"/>\u2022 id = the citation label<BR ALIGN=\"LEFT\"/>\u2022 document = the section text<BR ALIGN=\"LEFT\"/>"
          "\u2022 embedding = the list of numbers<BR ALIGN=\"LEFT\"/>\u2022 details = doc_id, doc_type, section, title, group", "#C5221F"),
        n("ask", "6. A question comes in", "Ticket text, or an agent's search.<BR ALIGN=\"LEFT\"/>It is turned into numbers the same way.", "#5F6368"),
        n("find", "7. Find the closest chunks", "Compare with every stored chunk (cosine).<BR ALIGN=\"LEFT\"/>Only handbook chunks for tickets,<BR ALIGN=\"LEFT\"/>only runbook chunks for incidents.<BR ALIGN=\"LEFT\"/>Best matches come back with label and score.", "#5F6368"),
        n("use", "8. Used in the answer", "The label is shown as the citation.<BR ALIGN=\"LEFT\"/>Read-only: nothing here changes a ticket.", "#5F6368"),
        '  files -> extract -> split -> embed -> store;',
        '  ask -> find -> use;',
        '  store -> find [style=dashed, label=" searched "];',
        '  note [shape=note, style=filled, fillcolor="#FFFBE6", color="#E0C060", fontsize=10, label="ChromaDB holds only the documents.\\nTickets, orders and incidents are in SQLite\\n(see er_diagram). Rebuild the store with\\npython -m app.ingest, inspect it with\\npython -m app.vector_info"];',
        '  note -> store [style=dotted, arrowhead=none];',
        '}'])


def main():
    docs = ROOT / "docs"
    (docs / "er_diagram.dot").write_text(build(), encoding="utf-8")
    (docs / "vector_store_diagram.dot").write_text(vector_dot(), encoding="utf-8")
    print("wrote docs/er_diagram.dot and docs/vector_store_diagram.dot")
    dot = shutil.which("dot")
    if not dot:
        print("Graphviz 'dot' not found: install it (https://graphviz.org/download/) and run this again for the .svg/.png.")
        return
    for name in ("er_diagram", "vector_store_diagram"):
        for fmt, extra in (("svg", []), ("png", ["-Gdpi=170"])):
            subprocess.run([dot, f"-T{fmt}", *extra, str(docs / f"{name}.dot"), "-o", str(docs / f"{name}.{fmt}")], check=True)
            print(f"wrote docs/{name}.{fmt}")


if __name__ == "__main__":
    main()
