-- 001: the original tables. Written with IF NOT EXISTS so it is safe on a database
-- that was created before migrations existed (the runner then just records it as applied).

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
