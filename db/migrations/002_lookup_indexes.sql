-- 002: indexes for the lookups added with ticket assignment, ticket visibility and incident linking.
-- Indexes only: no table or column changes, so existing data and code are unaffected.

CREATE INDEX IF NOT EXISTS ix_tickets_assigned ON tickets(assigned_agent);       -- "my queue" / per-agent filter
CREATE INDEX IF NOT EXISTS ix_tickets_incident ON tickets(incident_id);          -- tickets linked to an incident
CREATE INDEX IF NOT EXISTS ix_replies_ticket ON replies(ticket_id);              -- activity list on a ticket
CREATE INDEX IF NOT EXISTS ix_recommendations_ticket ON recommendations(ticket_id, id);   -- latest recommendation
CREATE INDEX IF NOT EXISTS ix_audit_ref ON audit(ref);                           -- history of one ticket / incident
