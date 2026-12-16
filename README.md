# KartNest Support & Incident Copilot

An incident-aware support copilot for a fictional online retailer. Agents resolve tickets with policy-grounded
recommendations (RAG), a monitoring feed detects incidents, a correlation step links ticket surges to incidents or
deployments, and **people make every final decision**. The AI recommends and drafts only; it cannot send, refund,
publish, restart, roll back or deploy.

## Quick start (VS Code, ~5 minutes)

Prerequisites: Python 3.10+ (3.11/3.12 recommended). Optional: [Ollama](https://ollama.com) for a local LLM.

```bash
# 1. open this folder in VS Code, then in the integrated terminal:
python -m venv .venv
# Windows:  .venv\Scripts\activate        macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt

# 2. create the database, load synthetic data, build the vector store, run incident detection
python -m app.seed

# 3. run the app
uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

Demo logins: `agent1 / agent123`, `agent2 / agent123` (Support Agent), `manager1 / manager123` (Support Manager).

Run the tests: `python -m pytest -q` (uses an isolated temp database and an offline embedder).

### Configuration (environment variables)
| Variable | Default | Meaning |
|---|---|---|
| `EMBED_BACKEND` | `auto` | `auto` = SBERT `all-MiniLM-L6-v2`, falling back to a hashing embedder if the model can't load; `sbert` = require SBERT; `hash` = offline fallback |
| `LLM_PROVIDER` | `none` | `none` = deterministic fallback; `ollama` = local LLM |
| `OLLAMA_URL` / `OLLAMA_MODEL` | `http://localhost:11434` / `llama3.2` | used when `LLM_PROVIDER=ollama` (`ollama pull llama3.2`) |
| `OLLAMA_TIMEOUT` | `25` | seconds to wait for the model before falling back to the template draft |
| `KN_DB`, `KN_CHROMA` | `data/app.db`, `data/chroma` | storage locations |

Example with a local LLM: `LLM_PROVIDER=ollama python -m app.seed && LLM_PROVIDER=ollama uvicorn app.main:app`
(PowerShell: `$env:LLM_PROVIDER="ollama"`). Use the same `EMBED_BACKEND` for `seed` and `uvicorn`.
The first run with SBERT downloads the model (~90 MB) once.

Thresholds (refund limit, error-rate threshold, heartbeat gap, surge size/window, deployment link window) are
editable at runtime through `PUT /api/config` (manager) and shown on the *Import & status* page.

**Demo clock:** the seed data is generated relative to "now" and the app clock is frozen at seed time so heartbeats never
look stale between runs. Re-run `python -m app.seed` for a fresh scenario; set `clock_mode` to `real` via the config API to use wall-clock time.

## Demonstrating the five scenarios (log in as `agent1`, then `manager1`)
| # | Scenario | Where to click | What you should see |
|---|---|---|---|
| 1 | Eligible refund | Ticket **T-1001** → Run AI analysis | *eligible*, §3.2 cited, no manager approval; edit + send reply; issue refund |
| 2 | Out-of-warranty | **T-1002** | *not eligible*, §4.5 cited, refusal with paid repair (₹299) alternative |
| 3 | Angry repeat customer | **T-1003** | E1/E2/E3 escalation, history shown, refund → pending → approve as `manager1` (Approvals) |
| 4 | Bad deployment + surge | Incidents → payment-gateway | One incident linked to DEP-002, 5 tickets / 5 orders, evidence + unlink; approve holding message as manager → banner on tickets; *Generate AI summary* → runbook steps with citations; checkout-service raises nothing |
| 5 | Silent service | Incidents → order-tracking | `missing_heartbeat`, no deployment linked; summary says cause **not determined**, lists missing data and next checks |

Negative tests: *Import & status* → import `data/seed/tickets_malformed.csv` (bad rows are rejected with reasons, unknown order kept with a warning).

## Architecture
```
Browser (static/index.html)
   │ REST + Bearer token
FastAPI (app/main.py) ── roles enforced here ── SQLite (data/app.db)
   │                         │ incidents.py: detection + correlation
   │ MCP client session      │ agent.py: workflow, drafts, audit
   ▼
MCP tool server (app/mcp_server.py, stdio)  ← the ONLY way the agent reads data
   │ tools.py (read-only): ticket, order, delivery, history, eligibility, warranty,
   │   metrics, heartbeats, deployments, incident, ticket cluster, search_handbook, search_runbooks
   ▼
RAG (app/rag.py + app/extract.py): docs/ (.md .txt .docx .pdf) → text extraction → section chunks → embeddings → ChromaDB (data/chroma) → semantic search
Optional: Ollama LLM (app/llm.py) polishes drafts/narrative; otherwise a labelled deterministic fallback is used.
```
**Technology choices.** FastAPI + SQLite (zero-setup, persistent, easy to inspect); ChromaDB (open-source vector store);
SBERT MiniLM (small, local, good semantic quality); MCP Python SDK (`mcp<2`) for the tool server; plain HTML + CSS + JavaScript frontend in `static/` (`index.html`, `style.css`, `app.js`; no build step).

### Model choices & honesty about generation
* **Retrieval is always real RAG**: ingestion → extraction → section-aware chunking → embeddings → vector store → semantic search.
  When SBERT is unavailable the hashing embedder is used and the status page/README say so (weaker retrieval).
* **Classification, eligibility and detection are deterministic rules** (transparent and testable), with a confidence score.
* **Without an LLM, replies/summaries are template-based and labelled `deterministic-fallback`** (shown in the UI). They are *not*
  presented as LLM analysis. With Ollama configured the draft is rewritten by the model, grounded on the same facts + cited passages.

### API summary
`POST /api/login` · `GET /api/me` · `GET|POST /api/tickets` · `GET /api/tickets/{id}` · `POST /api/tickets/{id}/analyze|reply|refund|escalate|close|assign` · `GET /api/agents` ·
`GET /api/approvals` · `POST /api/approvals/{id}/decide` (manager) · `POST /api/monitoring/{metrics|heartbeats|deployments}` ·
`POST /api/import/{tickets|metrics|heartbeats|deployments}?format=csv|json` · `POST /api/detect` · `GET /api/incidents[/{id}]` ·
`POST /api/incidents/{id}/summarize` · `POST /api/incidents/{id}/message/approve` (manager) · `POST /api/incidents/{id}/resolve` (manager) ·
`POST /api/incidents/{id}/unlink/{ticket_id}` · `GET /api/audit` (manager) · `GET /api/status` · `PUT /api/config` (manager) · `GET /api/rag/search`.
Interactive docs: `http://127.0.0.1:8000/docs`.

### Database
Two stores. **SQLite** (`data/app.db`) holds the structured records and **ChromaDB** (`data/chroma`) holds the searchable handbook and runbook sections.

| What | Where |
|---|---|
| Full schema, one readable file with a comment on every table | `db/schema.sql` |
| Versioned migrations that build and upgrade the database | `db/migrations/` (`001_initial_schema.sql`, `002_lookup_indexes.sql`), applied by `app/migrate.py` |
| ER diagram | `docs/er_diagram.svg` / `.png` (source: `.dot`) |
| ChromaDB layout and how documents become searchable | `docs/vector_store_diagram.svg` / `.png`, section "Document search store" of `docs/database.md` |
| Table-by-table data dictionary, relationships, how to change the schema | `docs/database.md` |

Tables: `users, sessions, customers, orders, refunds, tickets, recommendations, replies, approvals, deployments, metrics, heartbeats,
incidents, audit, config` (plus `schema_migrations`, which records the migrations already applied).

Migrations run automatically at start-up and by hand: `python -m app.migrate status` / `python -m app.migrate up`. Each file is applied once inside its own
transaction, a failed one is rolled back, and editing an applied file is refused (add a new migration instead). A `data/app.db` created before migrations
existed is adopted without losing data. Tests fail if `db/schema.sql` and the migrations disagree. Links such as `tickets.order_id` to `orders` are documented but
deliberately not database constraints, because an imported ticket with an unknown order must be kept and flagged. See `docs/database.md`.

Inspect the vector store with `python -m app.vector_info` (add a phrase to try a search). Redraw both diagrams with `python scripts/make_er_diagram.py` (needs Graphviz for the images).
Seed data comes from `scripts/generate_seed_data.py` (14 orders, 12 tickets, 3 services x 6 h metrics + heartbeats, 3 deployments, 3 users).

### Ticket assignment
Every ticket has an assignee (`tickets.assigned_agent`), shown in the queue, filterable (*Assigned to me*, *Unassigned*) and editable on the ticket page.
Managers can assign any agent. An agent can take an unassigned ticket or release their own, and cannot assign to others or take over someone else's ticket.
Each change is written to the audit log (`ticket_assigned`).

**Visibility (enforced by the API, not just the UI):** an agent sees only their own tickets and the unassigned pool; managers see everything.
Opening, analysing, replying, refunding, escalating, closing, assigning or unlinking another agent's ticket returns `403`. A customer's earlier
tickets still appear (read-only, not clickable) on the ticket page so repeat contacts (Handbook E1) are not missed. On an incident page an agent sees only the
linked tickets they may open, plus a note saying how many belong to other agents. The incident's impact numbers are not reduced. The demo data assigns
T-1001 to T-1003 to `agent1`, a share of the older tickets to each agent, and leaves the payment surge tickets unassigned.

### Refunds when the AI analysis cannot run
A refund normally needs a saved AI analysis (the eligibility checks are recorded). If the analysis cannot run, e.g. the MCP tool server is down, the ticket page offers a
**manual refund request**: amount plus a mandatory note (at least 10 characters). It always goes to the Support Manager (managers may issue it directly), is stored with
`approvals.analysis_mode = 'manual'`, appears on *Approvals* with a **No AI analysis** label and the note, and is written to the audit log. The eligibility rules are not
applied to it, so the manager must check the policy themselves. "Escalate to manager" never needed an analysis.

### Overview dashboard
The first page after login (`GET /api/overview`, read-only) shows service health from the recorded metrics and heartbeats (with a small error-rate sparkline per service), error-rate and latency history,
open tickets, open incidents and the SLA-at-risk count. Recent deployments and per-incident sentiment were removed from this page; the linked deployment is shown on each incident, and sentiment is still returned by `GET /api/overview` but is not displayed anywhere in the UI now. A service is *silent* when its last heartbeat is older than the allowed gap
**measured on the app's own clock** (frozen in demo mode), the same rule the incident detector uses. No dependency map is drawn because the data defines none.
`Ctrl+K` opens a page switcher. Theme: `static/theme.css` ("Midnight Indigo") loads after `style.css` and only overrides colours, radii and fonts.

### Knowledge documents and text extraction
`app/extract.py` turns **.md, .txt, .docx and .pdf** into section-structured text before chunking: Word heading styles and tables are mapped to
headings and rows; PDF and text files have their numbered headings (`4.5 Out-of-warranty claims`, `RB-2.`, `Appendix A.`) recognised
by pattern. Scanned PDFs (no text layer) are rejected with a clear message because OCR is out of scope. To add or change a document, put the file in `docs/`,
run `python -m app.ingest` (re-indexes only the documents, keeps tickets and the audit log) and restart the server. The *Import & status* page lists the indexed files.
If a document exists in several formats, the first of `.md`, `.docx`, `.pdf`, `.txt` is used.

## Sample documents (`docs/`)
| Document | How prepared |
|---|---|
| `support_policy_handbook.md` (about 4,200 words, roughly 8 pages) | **Generated with an AI assistant** for the fictional store KartNest (public store return/warranty policies used only as models), then read and edited for consistency with the seed data |
| `runbooks_and_past_incidents.md` (about 2,600 words, roughly 6 pages) | **Generated with an AI assistant** (public runbook/postmortem structures used as models), then edited |
Both are consistent with the synthetic data (categories, services, thresholds, refund rule (every refund needs manager approval), SLA table).
*(Update this table if you edit the documents differently.)*

## Assumptions
* Currency INR; "angry" = strongly negative sentiment by lexicon/caps/punctuation; promised delivery = order date + 5 days.
* Handbook rules are encoded in `tools.check_refund_eligibility`; the handbook text is retrieved and cited alongside them.
* An agent may unlink a wrong match; only managers approve holding messages, escalations, refunds above the limit and resolve incidents.
* Refunds/replies are **simulated** records; nothing external is called.

## Known limitations / incomplete
* Classifier is keyword/lexicon based (documented, deterministic); an LLM classifier would handle paraphrase better.
* No real-time push (refresh to see updates); no separate engineer role, dependency map or feedback buttons (optional items skipped).
* Sessions never expire; passwords are PBKDF2-hashed but this is a demo auth, not production auth.
* The resolution timer does not pause for "waiting for customer" (Handbook 2.3 rule 3) and managers cannot extend SLAs.
* Hashing-embedder fallback retrieves less accurately than SBERT.

## Submission artifacts checklist
Source + git history (`git init && git add . && git commit` in small steps) · this README · `CLAUDE.md` (AI coding instructions) ·
architecture/API/DB sections above · `tests/` (61 automated tests incl. negative cases, assignment permissions, ticket visibility, overview, document extraction and migrations; run `pytest -q`) ·
Still to add yourself: AI interaction evidence (export your coding sessions, remove secrets), development approach report, deployed URL and demo video.
