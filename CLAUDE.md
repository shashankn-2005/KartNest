# Project instructions for AI coding assistants

KartNest Support & Incident Copilot (FastAPI + SQLite + ChromaDB + MCP).

## Hard rules
- The agent is **read-only**. Never add MCP tools or endpoints that let the AI send replies, issue refunds, publish
  customer messages, or restart/roll back/deploy. Humans act through authenticated endpoints; every action is audited.
- Roles are enforced on the **backend** (`require(...)` in `app/main.py`), never only in the UI.
- Agent data access goes through the MCP server (`app/mcp_server.py` → `app/tools.py`); keep `tools.py` free of writes.
- When data is missing (e.g. a silent service), state what is missing and what is needed next. Never invent a cause.
- Label non-LLM output `deterministic-fallback`. Synthetic data only; no secrets in the repo.
- Schema changes go in a **new** numbered file in `db/migrations/` (never edit an applied one), plus `db/schema.sql` and `docs/database.md`; if you add a `tickets` column, update the positional INSERT in `app/seed.py`. Run `python scripts/make_er_diagram.py` afterwards.
- Keep `docs/` consistent with seed data (categories, services, thresholds).

## Commands
- Setup: `pip install -r requirements.txt` (keep `mcp<2`), then `python -m app.seed`
- Run: `uvicorn app.main:app --reload` · Test: `python -m pytest -q`
