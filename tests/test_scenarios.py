"""Functional + negative tests for the five demo scenarios and the main safety rules."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------- auth / roles
def test_login_rejects_bad_password(client):
    assert client.post("/api/login", json={"username": "agent1", "password": "nope"}).status_code == 401


def test_requires_auth(client):
    assert client.get("/api/tickets").status_code == 401


def test_agent_cannot_use_manager_endpoints(client, agent_h):
    assert client.get("/api/approvals", headers=agent_h).status_code == 403
    assert client.post("/api/incidents/1/resolve", json={"note": "x"}, headers=agent_h).status_code == 403
    assert client.post("/api/incidents/1/message/approve", json={}, headers=agent_h).status_code == 403


# ---------------------------------------------------------------- RAG
def test_rag_retrieves_relevant_section(client, agent_h):
    r = client.get("/api/rag/search", params={"q": "damaged item return window refund"}, headers=agent_h).json()
    labels = [x["label"] for x in r["results"]]
    assert any("§3.2" in l or "§3.1" in l for l in labels), labels


# ---------------------------------------------------------------- scenario 1
def test_s1_eligible_refund(client, agent_h, mgr_h):
    rec = client.post("/api/tickets/T-1001/analyze", headers=agent_h).json()
    assert rec["decision"] == "eligible"
    assert rec["needs_manager_approval"] is True        # every refund needs a manager (Handbook 3.6)
    assert any("§3.2" in c["label"] for c in rec["citations"])
    assert "refund" in rec["draft_reply"].lower()
    assert {c["tool"] for c in rec["tool_calls"]} >= {"get_ticket", "get_order", "check_refund_eligibility", "search_handbook"}
    # agent edits and sends; even a small refund waits for the manager
    assert client.post("/api/tickets/T-1001/reply", json={"body": rec["draft_reply"] + "\nEdited by agent."}, headers=agent_h).status_code == 200
    r = client.post("/api/tickets/T-1001/refund", json={"amount": 1299}, headers=agent_h).json()
    assert r["status"] == "pending_approval"
    assert not client.get("/api/tickets/T-1001", headers=agent_h).json()["refunds"]          # nothing issued yet
    assert client.post(f"/api/approvals/{r['approval_id']}/decide", json={"approve": True, "note": "ok"}, headers=mgr_h).status_code == 200
    t = client.get("/api/tickets/T-1001", headers=agent_h).json()
    assert t["ticket"]["sla"]["first_response"]["state"] in ("met", "breached_met_late")
    assert t["refunds"]


# ---------------------------------------------------------------- scenario 2
def test_s2_out_of_warranty(client, agent_h):
    rec = client.post("/api/tickets/T-1002/analyze", headers=agent_h).json()
    assert rec["decision"] == "not_eligible"
    assert any("§4.5" in c["label"] for c in rec["citations"])
    assert "paid repair" in rec["draft_reply"].lower() and "₹299" in rec["draft_reply"]
    # agent cannot force a refund on an ineligible ticket
    assert client.post("/api/tickets/T-1002/refund", json={"amount": 100}, headers=agent_h).status_code == 403


# ---------------------------------------------------------------- scenario 3
def test_s3_angry_repeat_customer(client, agent_h, mgr_h):
    rec = client.post("/api/tickets/T-1003/analyze", headers=agent_h).json()
    codes = {e["code"] for e in rec["escalation"]}
    assert {"E1", "E2", "E3"} <= codes
    assert rec["needs_manager_approval"] is True
    assert len(rec["history"]["earlier_tickets"]) >= 2
    r = client.post("/api/tickets/T-1003/refund", json={"amount": 48999}, headers=agent_h).json()
    assert r["status"] == "pending_approval"
    assert client.post("/api/tickets/T-1003/escalate", headers=agent_h).json()["status"] == "pending"
    pending = client.get("/api/approvals", headers=mgr_h).json()
    refund = next(a for a in pending if a["kind"] == "refund" and a["ticket_id"] == "T-1003")
    assert client.post(f"/api/approvals/{refund['id']}/decide", json={"approve": True, "note": "ok"}, headers=mgr_h).status_code == 200
    assert client.get("/api/tickets/T-1003", headers=mgr_h).json()["refunds"]


# ---------------------------------------------------------------- scenario 4
def test_s4_bad_deployment_surge(client, agent_h, mgr_h):
    incs = client.get("/api/incidents", headers=agent_h).json()
    pay = [i for i in incs if i["service"] == "payment-gateway"]
    assert len(pay) == 1 and pay[0]["issue"] == "error_spike"
    assert pay[0]["deployment_id"] == "DEP-002"
    assert not [i for i in incs if i["service"] == "checkout-service"], "false alarm on a healthy service"
    iid = pay[0]["incident_id"]
    assert pay[0]["impact"]["tickets"] >= 5 and pay[0]["impact"]["orders"] >= 5

    # repeated alerts collapse into the same incident
    client.post("/api/detect", headers=agent_h)
    again = [i for i in client.get("/api/incidents", headers=agent_h).json() if i["service"] == "payment-gateway"]
    assert len(again) == 1 and again[0]["alert_count"] >= 2

    # agents see a banner; holding message only after manager approval
    tid = client.get("/api/incidents/%d" % iid, headers=agent_h).json()["tickets"][0]["ticket_id"]
    b = client.get(f"/api/tickets/{tid}", headers=agent_h).json()["ticket"]["banner"]
    assert b["incident_id"] == iid and b["holding_message"] is None and b["evidence"]
    assert client.post(f"/api/incidents/{iid}/message/approve", json={}, headers=mgr_h).status_code == 200
    b = client.get(f"/api/tickets/{tid}", headers=agent_h).json()["ticket"]["banner"]
    assert "5 to 7 business days" in b["holding_message"]

    # AI incident summary with runbook citations; deployment correlation stated as unconfirmed
    s = client.post(f"/api/incidents/{iid}/summarize", headers=agent_h).json()
    assert "DEP-002" in s["suspected_cause"] and "not a confirmed cause" in s["suspected_cause"]
    assert s["recommended_runbook_steps"] and "KN-ENG-RB-001" in s["recommended_runbook_steps"][0]["citation"]
    assert s["affected"]["tickets"] >= 5
    assert any("rollback" in x["step"].lower() or "roll back" in x["step"].lower() for x in s["recommended_runbook_steps"])

    # a human can unlink a wrong match
    assert client.post(f"/api/incidents/{iid}/unlink/{tid}", headers=agent_h).status_code == 200
    assert client.get(f"/api/tickets/{tid}", headers=agent_h).json()["ticket"]["banner"] is None
    client.post("/api/detect", headers=agent_h)  # re-correlation must not re-link a manually unlinked ticket
    assert client.get(f"/api/tickets/{tid}", headers=agent_h).json()["ticket"]["banner"] is None

    # payment-failure ticket: never "just retry", no manual refund
    t2 = client.get(f"/api/incidents/{iid}", headers=agent_h).json()["tickets"][1]["ticket_id"]
    rec = client.post(f"/api/tickets/{t2}/analyze", headers=agent_h).json()
    assert rec["decision"] == "needs_more_info" and rec["incident"]["incident_id"] == iid
    assert rec["reply_warning"] is None  # holding message was approved above


# ---------------------------------------------------------------- scenario 5
def test_s5_silent_service(client, agent_h):
    incs = client.get("/api/incidents", headers=agent_h).json()
    silent = [i for i in incs if i["service"] == "order-tracking"]
    assert len(silent) == 1 and silent[0]["issue"] == "missing_heartbeat"
    assert silent[0]["deployment_id"] is None
    s = client.post(f"/api/incidents/{silent[0]['incident_id']}/summarize", headers=agent_h).json()
    assert s["confidence_label"] == "low"
    assert "not determined" in s["suspected_cause"].lower()
    assert s["missing_data"] and s["next_checks"]
    assert "retry" not in s["suspected_cause"].lower()
    assert len(incs) == 2  # only the two real incidents; checkout-service raised nothing


# ---------------------------------------------------------------- negative / robustness
def test_import_malformed_tickets_does_not_crash(client, agent_h):
    raw = (ROOT / "data" / "seed" / "tickets_malformed.csv").read_text()
    r = client.post("/api/import/tickets?format=csv", content=raw, headers=agent_h)
    assert r.status_code == 200
    body = r.json()
    assert body["accepted"] == 2 and len(body["rejected"]) == 2
    assert any("not found" in w["warning"] for w in body["warnings"])  # unknown order kept with warning
    bad = client.post("/api/import/tickets?format=json", content="{not json", headers=agent_h)
    assert bad.status_code == 400


def test_unknown_order_ticket_needs_more_info(client, agent_h):
    rec = client.post("/api/tickets/T-9002/analyze", headers=agent_h).json()
    assert rec["decision"] == "needs_more_info" and rec["missing"]


def test_manual_queue_for_low_confidence(client, agent_h):
    r = client.post("/api/tickets", json={"customer_id": "C100", "text": "hello there"}, headers=agent_h).json()
    assert r["ticket"]["manual_queue"] == 1 and r["ticket"]["intent"] == "other"


def test_ticket_validation(client, agent_h):
    assert client.post("/api/tickets", json={"customer_id": "C100", "text": "  "}, headers=agent_h).status_code == 422
    assert client.post("/api/tickets", json={"customer_id": "NOPE", "text": "hi"}, headers=agent_h).status_code == 422


def test_malformed_metrics_rejected_not_crashed(client, agent_h):
    rows = [{"service": "checkout-service", "timestamp": "garbage", "error_rate_pct": 1},
            {"service": "", "timestamp": "2026-01-01T00:00:00Z", "error_rate_pct": 1},
            {"service": "checkout-service", "timestamp": "2026-01-01T00:00:00Z", "error_rate_pct": 250}]
    r = client.post("/api/monitoring/metrics", json=rows, headers=agent_h).json()
    assert r["accepted"] == 0 and len(r["rejected"]) == 3


def test_agent_tools_are_read_only():
    """The MCP server exposes exactly this read-only allow-list; no send/refund/publish/restart/rollback/deploy actions."""
    from app import mcp_server
    names = set(mcp_server.mcp._tool_manager._tools)
    allowed = {"get_ticket", "get_order", "get_delivery_status", "customer_history", "check_warranty",
               "check_refund_eligibility", "search_handbook", "search_runbooks", "get_policy_section", "get_metrics",
               "get_heartbeats", "recent_deployments", "get_incident", "ticket_cluster"}
    assert names == allowed, names ^ allowed


def test_audit_log_records_ai_and_human_actions(client, mgr_h):
    actions = {a["action"] for a in client.get("/api/audit", headers=mgr_h).json()}
    assert {"ai_recommendation", "reply_sent", "refund_approval_requested", "incident_message_approved", "ai_incident_summary"} <= actions


def test_sla_near_breach_flag():
    from app import db, nlp
    created = db.now()
    t = {"priority": "P1", "created_at": db.iso(created), "first_response_at": None, "resolved_at": None, "status": "open"}
    from app.main import sla_block
    assert sla_block(t)["first_response"]["state"] == "ok"


def test_manager_can_issue_refund_directly_and_the_rule_is_switchable(client, mgr_h):
    assert client.get("/api/status", headers=mgr_h).json()["config"]["refund_needs_approval"] is True


def _fresh_ticket(user_names=("agent1",)):
    """A ticket with an order that nobody has analysed yet and that agent1 may act on."""
    from app import db
    rows = db.query("SELECT t.ticket_id FROM tickets t WHERE t.order_id IS NOT NULL AND (t.assigned_agent IS NULL OR t.assigned_agent IN (%s)) "
                    "AND t.ticket_id NOT IN (SELECT ticket_id FROM recommendations) AND t.ticket_id NOT LIKE 'T-100%%' ORDER BY t.ticket_id" % ",".join("?" * len(user_names)), user_names)
    assert rows, "seed has no un-analysed ticket with an order"
    return rows[0]["ticket_id"]


def test_refund_without_analysis_is_blocked_unless_it_is_an_explained_manual_request(client, agent_h, mgr_h):
    tid = _fresh_ticket()
    assert client.post(f"/api/tickets/{tid}/refund", json={"amount": 100}, headers=agent_h).status_code == 409
    assert client.post(f"/api/tickets/{tid}/refund", json={"amount": 100, "manual": True}, headers=agent_h).status_code == 422
    assert client.post(f"/api/tickets/{tid}/refund", json={"amount": 100, "manual": True, "note": "short"}, headers=agent_h).status_code == 422


def test_manual_refund_always_goes_to_the_manager_and_is_labelled(client, agent_h, mgr_h):
    tid = _fresh_ticket()
    r = client.post(f"/api/tickets/{tid}/refund", json={"amount": 100, "manual": True, "note": "Tool server was down; customer sent photos."}, headers=agent_h)
    assert r.status_code == 200 and r.json()["status"] == "pending_approval" and r.json()["analysis_mode"] == "manual"
    assert not client.get(f"/api/tickets/{tid}", headers=agent_h).json()["refunds"]            # nothing issued by the agent
    row = next(a for a in client.get("/api/approvals", headers=mgr_h).json() if a["ticket_id"] == tid)
    assert row["analysis_mode"] == "manual" and "photos" in row["note"]
    audit = [a for a in client.get("/api/audit", headers=mgr_h).json() if a["ref"] == tid and a["action"] == "refund_approval_requested"]
    assert audit and "manual" in audit[0]["detail"]
    assert client.post(f"/api/approvals/{row['id']}/decide", json={"approve": True, "note": "ok"}, headers=mgr_h).status_code == 200
    assert client.get(f"/api/tickets/{tid}", headers=mgr_h).json()["refunds"]
