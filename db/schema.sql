-- =====================================================================================================
-- KartNest Support & Incident Copilot: complete SQLite schema (the result of ALL migrations)
--
-- This file is the readable reference. The app does not run it directly. It builds the same schema by
-- applying db/migrations/*.sql in order (python -m app.migrate up), and tests/test_migrations.py fails if
-- the two ever disagree. To change the schema: add a NEW migration, then update this file to match.
--
-- Links between tables (for example tickets.order_id -> orders.order_id) are described in docs/database.md
-- and drawn in docs/er_diagram.svg. They are deliberately NOT declared as FOREIGN KEY constraints, because
-- an imported ticket that names an unknown order must be kept and flagged, not rejected (Assignment 02).
-- All timestamps are UTC text in ISO 8601 form, e.g. 2026-12-16T01:36:00Z.
-- =====================================================================================================

-- ---- people and access ---------------------------------------------------------------------------
-- Support staff who can sign in. role is 'agent' or 'manager'. Passwords are stored as salted PBKDF2 hashes.
CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw_hash TEXT, salt TEXT, role TEXT, name TEXT);
-- One row per sign-in. token is the bearer token the browser sends with every request.
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, username TEXT, created_at TEXT);

-- ---- shop data -------------------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS customers(customer_id TEXT PRIMARY KEY, name TEXT, email TEXT);
-- items is a JSON list of {name, ...}. payment_status: paid | failed ... delivery_status: delivered | not_shipped ...
-- warranty_end_date is NULL when the category has no warranty.
CREATE TABLE IF NOT EXISTS orders(order_id TEXT PRIMARY KEY, customer_id TEXT, category TEXT, items TEXT,
  price REAL, payment_status TEXT, delivery_status TEXT, placed_at TEXT, delivery_date TEXT, warranty_end_date TEXT);
-- Refunds actually issued (simulated, no money moves).
CREATE TABLE IF NOT EXISTS refunds(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, ticket_id TEXT,
  amount REAL, status TEXT, created_at TEXT);

-- ---- support tickets -------------------------------------------------------------------------------
-- One customer request. intent / urgency / sentiment / confidence / priority / manual_queue come from the classifier.
-- assigned_agent is a users.username (NULL = unassigned pool). incident_id / deployment_id / link_evidence are set
-- when a ticket surge is linked to an incident or a deployment; unlinked = 1 when an agent removed a wrong link.
-- first_response_at / resolved_at stop the two SLA timers.
CREATE TABLE IF NOT EXISTS tickets(ticket_id TEXT PRIMARY KEY, customer_id TEXT, channel TEXT, text TEXT,
  order_id TEXT, created_at TEXT, status TEXT, assigned_agent TEXT, intent TEXT, urgency TEXT, sentiment TEXT,
  confidence REAL, priority TEXT, manual_queue INTEGER DEFAULT 0, first_response_at TEXT, resolved_at TEXT,
  incident_id INTEGER, deployment_id TEXT, unlinked INTEGER DEFAULT 0, link_evidence TEXT);
CREATE INDEX IF NOT EXISTS ix_tickets_order ON tickets(order_id);
CREATE INDEX IF NOT EXISTS ix_tickets_intent ON tickets(intent, created_at);
CREATE INDEX IF NOT EXISTS ix_tickets_assigned ON tickets(assigned_agent);
CREATE INDEX IF NOT EXISTS ix_tickets_incident ON tickets(incident_id);
-- The AI's latest answer for a ticket, stored whole as JSON in payload (decision, reasoning, citations, tool calls, draft).
CREATE TABLE IF NOT EXISTS recommendations(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT, created_at TEXT,
  created_by TEXT, payload TEXT);
CREATE INDEX IF NOT EXISTS ix_recommendations_ticket ON recommendations(ticket_id, id);
-- Replies a person sent. draft_body keeps the AI draft so reviewers can see what the person changed.
CREATE TABLE IF NOT EXISTS replies(id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id TEXT, body TEXT, draft_body TEXT,
  sent_by TEXT, sent_at TEXT);
CREATE INDEX IF NOT EXISTS ix_replies_ticket ON replies(ticket_id);
-- Manager decisions. kind is 'refund' or 'escalation'. status: pending | approved | rejected.
CREATE TABLE IF NOT EXISTS approvals(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, ticket_id TEXT, amount REAL,
  status TEXT, requested_by TEXT, requested_at TEXT, decided_by TEXT, decided_at TEXT, note TEXT,
  analysis_mode TEXT DEFAULT 'ai');   -- 'ai' | 'manual' (refund asked for without a saved AI analysis)

-- ---- monitoring and incidents ----------------------------------------------------------------------
-- A "service" is identified by its name (checkout-service, payment-gateway, order-tracking). There is no services table.
CREATE TABLE IF NOT EXISTS deployments(deployment_id TEXT PRIMARY KEY, service TEXT, version TEXT, deployed_at TEXT, owner TEXT);
-- One reading every 5 minutes per service.
CREATE TABLE IF NOT EXISTS metrics(service TEXT, timestamp TEXT, error_rate_pct REAL, latency_ms REAL, requests INTEGER,
  PRIMARY KEY(service, timestamp));
-- "Still alive" signal from each service. A long silence opens a missing-heartbeat incident.
CREATE TABLE IF NOT EXISTS heartbeats(service TEXT, timestamp TEXT, status TEXT, PRIMARY KEY(service, timestamp));
-- issue: error_spike | missing_heartbeat. status: open | resolved. evidence and summary are JSON.
-- message_status: draft | approved (agents may only use the holding message once a manager approved it).
CREATE TABLE IF NOT EXISTS incidents(incident_id INTEGER PRIMARY KEY AUTOINCREMENT, service TEXT, issue TEXT,
  status TEXT, started_at TEXT, detected_at TEXT, deployment_id TEXT, alert_count INTEGER DEFAULT 1, evidence TEXT,
  summary TEXT, holding_message TEXT, message_status TEXT, resolved_note TEXT, resolved_at TEXT, resolved_by TEXT);

-- ---- accountability and settings -------------------------------------------------------------------
-- Append-only history of human actions and AI runs. ref is the ticket id or incident id the action was about.
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, actor TEXT, action TEXT, ref TEXT, detail TEXT);
CREATE INDEX IF NOT EXISTS ix_audit_ref ON audit(ref);
-- Thresholds a manager can change (refund limit, error-rate limit, ...) plus the demo clock. value is JSON.
CREATE TABLE IF NOT EXISTS config(key TEXT PRIMARY KEY, value TEXT);

-- ---- migration bookkeeping (created by app/migrate.py, not by a migration file) ---------------------
CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, name TEXT, checksum TEXT, applied_at TEXT);
