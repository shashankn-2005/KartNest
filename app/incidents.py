"""Incident detection (error spikes, missing heartbeats) and ticket<->incident correlation."""
import json
from datetime import timedelta

from .db import audit, execute, get_config, iso, now, parse_ts, query

INTENT_SERVICE = {"payment_failure": "payment-gateway", "delivery_delay": "order-tracking"}
HOLDING = {  # mirrors the customer message templates in the runbooks (sections 1.4 / 2.4 / 3.4)
    "checkout-service": "We are aware that some customers are having trouble placing orders. Our team is working on it. "
                        "Your cart is safe. Please try again in about 30 minutes. We will update you by {t}.",
    "payment-gateway": "Some customers are seeing failed payments at the moment. If money has been deducted, it will be "
                       "returned automatically to your account within 5 to 7 business days, and you do not need to pay "
                       "again. Please avoid retrying the payment for now. We will update you by {t}.",
    "order-tracking": "Order tracking may be showing older information right now. Your order is not affected, and "
                      "delivery continues as planned. Tracking will update as soon as the issue is fixed. "
                      "We will update you by {t}.",
}


def _services():
    rows = query("SELECT service FROM metrics UNION SELECT service FROM heartbeats UNION SELECT service FROM deployments")
    return sorted(r["service"] for r in rows)


def _find_deployment(service, started_at, window_min):
    start = parse_ts(started_at)
    deps = query("SELECT * FROM deployments WHERE service=? AND deployed_at<=? AND deployed_at>=? ORDER BY deployed_at DESC",
                 (service, iso(start), iso(start - timedelta(minutes=window_min))))
    return deps[0] if deps else None


def _open_or_merge(service, issue, started_at, evidence, cfg):
    """One active incident per (service, issue). Repeated alerts collapse into it."""
    active = query("SELECT * FROM incidents WHERE service=? AND issue=? AND status!='resolved'", (service, issue), one=True)
    if active:
        execute("UPDATE incidents SET alert_count=alert_count+1, evidence=? WHERE incident_id=?",
                (json.dumps(evidence), active["incident_id"]))
        return active["incident_id"], False
    if query("SELECT 1 FROM incidents WHERE service=? AND issue=? AND started_at=?", (service, issue, started_at), one=True):
        return None, False  # same condition already handled and resolved
    dep = _find_deployment(service, started_at, cfg["deploy_link_window_minutes"])
    if dep:
        mins = round((parse_ts(started_at) - parse_ts(dep["deployed_at"])).total_seconds() / 60)
        evidence = evidence + [f"Deployment {dep['deployment_id']} ({service} {dep['version']}) went out {mins} min before the incident started."]
    t = (now() + timedelta(minutes=30)).strftime("%H:%M UTC")
    iid = execute("INSERT INTO incidents(service,issue,status,started_at,detected_at,deployment_id,alert_count,evidence,"
                  "holding_message,message_status) VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (service, issue, "open", started_at, iso(now()), dep["deployment_id"] if dep else None, 1,
                   json.dumps(evidence), HOLDING.get(service, "We are investigating an issue and will update you soon.").format(t=t),
                   "draft"))
    audit("system", "incident_created", iid, {"service": service, "issue": issue, "deployment": dep and dep["deployment_id"]})
    return iid, True


def detect_incidents():
    cfg, n = get_config(), now()
    created, merged = [], []
    for svc in _services():
        pts = query("SELECT * FROM metrics WHERE service=? ORDER BY timestamp DESC LIMIT 200", (svc,))
        streak = []
        for p in pts:
            if p["error_rate_pct"] is not None and p["error_rate_pct"] > cfg["error_rate_threshold"]:
                streak.append(p)
            else:
                break
        fresh = pts and (n - parse_ts(pts[0]["timestamp"])).total_seconds() <= 30 * 60
        if fresh and len(streak) >= cfg["consecutive_points"]:
            ev = [f"Error rate {streak[0]['error_rate_pct']}% (threshold {cfg['error_rate_threshold']}%) for "
                  f"{len(streak)} consecutive points, since {streak[-1]['timestamp']}."]
            iid, new = _open_or_merge(svc, "error_spike", streak[-1]["timestamp"], ev, cfg)
            (created if new else merged).append(iid) if iid else None

        last = query("SELECT timestamp FROM heartbeats WHERE service=? ORDER BY timestamp DESC LIMIT 1", (svc,), one=True)
        if last:
            gap = (n - parse_ts(last["timestamp"])).total_seconds() / 60
            if gap > cfg["heartbeat_gap_minutes"]:
                ev = [f"No heartbeat for {round(gap)} min (allowed {cfg['heartbeat_gap_minutes']}); last seen {last['timestamp']}."]
                lastm = query("SELECT timestamp FROM metrics WHERE service=? ORDER BY timestamp DESC LIMIT 1", (svc,), one=True)
                if not lastm or (n - parse_ts(lastm["timestamp"])).total_seconds() / 60 > cfg["heartbeat_gap_minutes"]:
                    ev.append("No metric points are arriving from this service either.")
                iid, new = _open_or_merge(svc, "missing_heartbeat", last["timestamp"], ev, cfg)
                (created if new else merged).append(iid) if iid else None
    return {"created": created, "merged": merged}


def correlate_tickets():
    """Detect ticket surges (same intent, N tickets in a window) and link them to an incident or recent deployment."""
    cfg, n = get_config(), now()
    start = iso(n - timedelta(minutes=cfg["surge_window_minutes"]))
    surges = []
    for intent, svc in INTENT_SERVICE.items():
        ts = query("SELECT * FROM tickets WHERE intent=? AND created_at>=? AND status!='closed' AND unlinked=0 "
                   "ORDER BY created_at", (intent, start))
        if len(ts) < cfg["surge_ticket_count"]:
            continue
        inc = query("SELECT * FROM incidents WHERE service=? AND status!='resolved' ORDER BY started_at DESC", (svc,), one=True)
        dep = None
        if inc and inc["deployment_id"]:
            dep = query("SELECT * FROM deployments WHERE deployment_id=?", (inc["deployment_id"],), one=True)
        if not dep:
            dep = (query("SELECT * FROM deployments WHERE service=? AND deployed_at<=? AND deployed_at>=? "
                         "ORDER BY deployed_at DESC", (svc, iso(n), iso(n - timedelta(minutes=cfg["surge_window_minutes"] + 60))), one=True))
        if not inc and not dep:
            continue
        ev = (f"{len(ts)} '{intent}' tickets in the last {cfg['surge_window_minutes']} min (surge threshold "
              f"{cfg['surge_ticket_count']}); this intent maps to {svc}.")
        if inc:
            ev += f" Incident #{inc['incident_id']} ({inc['issue']}) on {svc} started {inc['started_at']}."
        if dep:
            ev += f" Deployment {dep['deployment_id']} ({dep['version']}) went out {dep['deployed_at']}."
        for t in ts:
            execute("UPDATE tickets SET incident_id=?, deployment_id=?, link_evidence=? WHERE ticket_id=?",
                    (inc["incident_id"] if inc else None, dep["deployment_id"] if dep else None, ev, t["ticket_id"]))
        surges.append({"intent": intent, "service": svc, "tickets": len(ts),
                       "incident_id": inc["incident_id"] if inc else None, "deployment_id": dep["deployment_id"] if dep else None})
        audit("system", "surge_linked", svc, surges[-1])
    return {"surges": surges}


def impact(incident_id):
    ts = query("SELECT ticket_id, order_id FROM tickets WHERE incident_id=?", (incident_id,))
    return {"tickets": len(ts), "orders": len({t["order_id"] for t in ts if t["order_id"]})}


def unlink_ticket(ticket_id, actor):
    t = query("SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,), one=True)
    if not t or not (t["incident_id"] or t["deployment_id"]):
        return False
    execute("UPDATE tickets SET incident_id=NULL, deployment_id=NULL, link_evidence=NULL, unlinked=1 WHERE ticket_id=?", (ticket_id,))
    audit(actor, "ticket_unlinked", ticket_id, {"was_incident": t["incident_id"], "was_deployment": t["deployment_id"]})
    return True


def run_all():
    d = detect_incidents()
    c = correlate_tickets()
    return {**d, **c}
