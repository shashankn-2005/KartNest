# Database design

The copilot keeps its information in two places:

| Store | What it holds | Where it lives |
|---|---|---|
| **SQLite** | Everything structured: people, customers, orders, tickets, replies, approvals, incidents, monitoring readings, the audit log and settings | `data/app.db` |
| **ChromaDB** | Only the searchable text of the handbook and the runbooks, split into sections | `data/chroma/` |

Both can be rebuilt from files in the project, so neither is the only copy of anything important: the sample records come from `data/seed/`, the documents from `docs/`.

## Files

| File | What it is for |
|---|---|
| `db/schema.sql` | The complete schema in one readable file, with a comment on every table. This is the reference to read. |
| `db/migrations/001_initial_schema.sql`, `002_lookup_indexes.sql` | The numbered steps that actually build (or upgrade) the database. |
| `app/migrate.py` | Applies the migrations. Runs automatically when the app starts. |
| `docs/er_diagram.svg` / `.png` / `.dot` | The entity-relationship (ER) diagram. |
| `docs/vector_store_diagram.svg` / `.png` | How documents become searchable. |
| `scripts/make_er_diagram.py` | Redraws both diagrams from the real schema, so they cannot go out of date. |
| `app/vector_info.py` | Shows what is inside the ChromaDB store. |

## ER diagram

![ER diagram](er_diagram.png)

The same relationships in text form (GitHub and the VS Code Mermaid preview draw this):

```mermaid
erDiagram
    customers ||--o{ orders : places
    customers ||--o{ tickets : writes
    orders |o--o{ tickets : "is about"
    orders ||--o{ refunds : "is refunded by"
    tickets |o--o{ refunds : "caused"
    tickets ||--o{ replies : has
    tickets ||--o{ recommendations : "gets AI advice"
    tickets ||--o{ approvals : "needs"
    users |o--o{ tickets : "is assigned"
    users ||--o{ sessions : "signs in"
    incidents |o--o{ tickets : "groups"
    deployments |o--o{ tickets : "is linked to"
    deployments |o--o{ incidents : "may cause"
```

### Relationships

Each row reads "one *parent* has many *children*". "Optional" means the child can exist without a parent.

| Parent | Child | Linked by | Optional? | In plain words |
|---|---|---|---|---|
| `customers` | `orders` | `orders.customer_id` | no | A customer places many orders. |
| `customers` | `tickets` | `tickets.customer_id` | no | A customer can write many tickets. |
| `orders` | `tickets` | `tickets.order_id` | yes | A ticket may be about an order. The order id may also be wrong or unknown. |
| `orders` | `refunds` | `refunds.order_id` | no | A refund is always for an order. |
| `tickets` | `refunds` | `refunds.ticket_id` | yes | A refund is usually the result of a ticket. |
| `tickets` | `replies` | `replies.ticket_id` | no | Every reply belongs to one ticket. |
| `tickets` | `recommendations` | `recommendations.ticket_id` | no | Each AI analysis is saved against its ticket. |
| `tickets` | `approvals` | `approvals.ticket_id` | no | A manager decision is about one ticket. |
| `users` | `tickets` | `tickets.assigned_agent` | yes | An agent owns many tickets. Unassigned tickets have no owner. |
| `users` | `sessions` | `sessions.username` | no | One person can be signed in several times. |
| `incidents` | `tickets` | `tickets.incident_id` | yes | A ticket surge is linked to one incident. |
| `deployments` | `tickets` | `tickets.deployment_id` | yes | A surge can be linked to a release without an incident. |
| `deployments` | `incidents` | `incidents.deployment_id` | yes | An incident may be traced to a release. |

Two links are only by name or by id text and are not drawn as lines:

- A **service** (`checkout-service`, `payment-gateway`, `order-tracking`) is just a name. `metrics`, `heartbeats`, `deployments` and `incidents` all carry it. There is no `services` table.
- `audit.ref` holds a ticket id or an incident id, depending on the action.

**Why the links are not enforced by the database.** The assignment requires that a ticket naming an unknown order is *kept and flagged*, not rejected. A database-level FOREIGN KEY would refuse that row. So the rules are applied in the code (for example, import warns about an unknown order) and written down here.

## Data dictionary

Times are UTC text such as `2026-12-16T01:36:00Z`. A column marked *JSON* holds structured text that the code reads back.

### People and access
- **`users`**: staff who can sign in. `role` is `agent` or `manager`. Passwords are stored only as a salted hash (`pw_hash`, `salt`).
- **`sessions`**: one row per sign-in. `token` is what the browser sends to prove who is asking.

### Shop data
- **`customers`**: `customer_id`, `name`, `email`.
- **`orders`**: what was bought and what happened to it. `items` is JSON. `payment_status` is `paid` or `failed`. `delivery_status` is `delivered` or `not_shipped`. `warranty_end_date` is empty when the category has no warranty.
- **`refunds`**: refunds that were issued. They are simulated, so no money moves.

### Support tickets
- **`tickets`**: one customer request. Filled in by the classifier: `intent` (`payment_failure`, `warranty`, `refund`, `return`, `delivery_delay`, `other`), `urgency`, `sentiment`, `confidence`, `priority` (P1 to P4) and `manual_queue` (1 when the classifier was not sure). `status` is `open`, `waiting_customer`, `escalated` or `closed`. `assigned_agent` is the owner (empty = unassigned pool). `first_response_at` and `resolved_at` stop the two SLA timers. `incident_id`, `deployment_id` and `link_evidence` record why a ticket was linked to an incident or release, and `unlinked` is 1 if an agent removed a wrong link.
- **`recommendations`**: each AI analysis, saved whole as JSON in `payload` (decision, reasoning, citations, tool calls, draft reply).
- **`replies`**: replies a person sent. `draft_body` keeps the AI draft so a reviewer can see what the person changed.
- **`approvals`**: decisions a manager must make. `kind` is `refund` or `escalation`. `status` is `pending`, `approved` or `rejected`. `analysis_mode` is `ai` (the refund was requested after a saved analysis) or `manual` (requested without one, with a mandatory note; the Approvals page shows a "No AI analysis" label so the manager knows the eligibility checks were not run).

### Monitoring and incidents
- **`deployments`**: a release of a service (`version`, `deployed_at`, `owner`).
- **`metrics`**: one reading every 5 minutes per service: error rate, latency, request count. The key is service + time.
- **`heartbeats`**: a "still alive" signal. A long silence opens an incident.
- **`incidents`**: a detected problem. `issue` is `error_spike` or `missing_heartbeat`. `status` is `open` or `resolved`. `alert_count` counts duplicate alerts merged into this one. `evidence` and `summary` are JSON. `holding_message` is the customer message and `message_status` (`draft` or `approved`) says whether a manager has approved it for agents.

### Accountability and settings
- **`audit`**: an append-only history of human actions and AI runs (who, what, which ticket or incident, details as JSON).
- **`config`**: thresholds a manager can change (refund limit, error-rate limit, heartbeat gap) and the demo clock. `value` is JSON.
- **`schema_migrations`**: which migrations have been applied (see below).

### Indexes
Lookups that are used often have an index: tickets by order, intent, assigned agent and incident; replies and AI recommendations by ticket; audit by `ref`.

## Changing the schema (migrations)

The database is built by applying the files in `db/migrations/` in number order, each once, each inside its own transaction. The `schema_migrations` table remembers which ones ran, so starting the app (or `python -m app.seed`) always brings any database up to date without losing data.

```
python -m app.migrate status     # applied or pending, one line per migration
python -m app.migrate up         # apply anything pending (the app also does this at start-up)
```

To change the schema:

1. Add the next numbered file, for example `db/migrations/003_add_ticket_tags.sql`. Use names like `NNN_short_name.sql` with no gaps in the numbers.
2. Write SQL that is safe for existing data (`ALTER TABLE ... ADD COLUMN`, `CREATE INDEX IF NOT EXISTS`).
3. Update `db/schema.sql` so it shows the new result.
4. If you add a column to `tickets`, also update the `INSERT INTO tickets VALUES(...)` line in `app/seed.py`, which lists columns by position.
5. Run `python -m pytest -q`. A test fails if `db/schema.sql` and the migrations disagree, and another if a table is missing from this page.
6. Run `python scripts/make_er_diagram.py` to redraw the diagram.

Safety rules the runner enforces:

- **Applied migrations are locked.** Each file's checksum is stored. If an applied file is edited, start-up stops with a clear message telling you to add a new migration instead.
- **All or nothing.** If a migration fails, its changes are rolled back and nothing is recorded.
- **Older databases are adopted.** A `data/app.db` created before migrations existed already has the tables. `001` is written with `IF NOT EXISTS`, so it is simply recorded and `002` adds the new indexes. No data is touched.

## Document search store (ChromaDB)

![How documents become searchable](vector_store_diagram.png)

- **What is stored.** One record per handbook or runbook section (the handbook currently makes 65, the runbooks 41). Each record has an `id` (the citation label, for example `KN-SUP-HB-001 §3.2`), the section text, its list of numbers (the *embedding*), and details: `doc_id`, `doc_type` (`handbook` or `runbook`), `section`, `title` and `group` (which service a runbook section is about).
- **Collection name.** `kartnest_` plus the embedder name. With the default SBERT model it is `kartnest_sbert_all_minilm_l6_v2`, and each section becomes 384 numbers. Without the model, the offline fallback is `kartnest_hashing_fallback` with 512 numbers per section. The fallback works but finds the right section less reliably, and the *Import & status* page shows which one is active.
- **How a search works.** The question is turned into numbers the same way, compared with every stored section using cosine similarity, and the closest few come back with their label and a score. Tickets search only `handbook` records. Incidents search only `runbook` records, narrowed to the service's `group`.
- **Read-only for the AI.** The assistant reaches the store only through the read-only search tools, so it cannot change a document or a record.
- **Keeping it in step.** A document or embedder change needs a rebuild: `python -m app.ingest` (documents only) or `python -m app.seed` (everything, resets the sample data). Rebuilding replaces the whole store each time. Then restart the server.
- **Looking inside.** `python -m app.vector_info` prints the collection, embedder, section counts and the details stored. Add a phrase to try a search: `python -m app.vector_info "refund for a damaged item"`.

## Keeping or resetting data

- `python -m app.seed` deletes `data/app.db`, rebuilds it through the migrations, reloads the sample data and re-indexes the documents. Use it to start fresh.
- To keep your data and only upgrade the structure, run `python -m app.migrate up`.
- To copy a database, stop the server and copy `data/app.db` (and `data/chroma/` if you want the same index).
