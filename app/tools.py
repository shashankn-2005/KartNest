"""Application tools. These are exposed to the agent ONLY through the MCP server (app/mcp_server.py).
All tools are read-only: the agent can look things up but never send, refund, publish, restart or deploy."""
import json
import re
from datetime import timedelta

from . import nlp, rag
from .db import get_config, iso, now, parse_ts, query

HB = "KN-SUP-HB-001"
WARRANTY_MONTHS = {"electronics": 12, "appliances": 24, "accessories": 6, "home": 6, "fashion": 0}
LEGAL_RE = re.compile(r"\b(consumer court|legal notice|lawyer|chargeback|sue)\b", re.I)
EVIDENCE_RE = re.compile(r"\b(photo|photos|picture|video|attached|attachment|image)\b", re.I)


def _days(a, b):
    return (b - a).total_seconds() / 86400


def get_ticket(ticket_id):
    t = query("SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,), one=True)
    return t or {"error": f"ticket {ticket_id} not found"}


def get_order(order_id):
    o = query("SELECT * FROM orders WHERE order_id=?", (order_id,), one=True)
    if not o:
        return {"error": f"order {order_id} not found"}
    o["items"] = json.loads(o["items"]) if o.get("items") else []
    return o


def get_delivery_status(order_id):
    o = get_order(order_id)
    if "error" in o:
        return o
    n = now()
    res = {"order_id": order_id, "delivery_status": o["delivery_status"], "delivery_date": o["delivery_date"],
           "placed_at": o["placed_at"]}
    if o["delivery_date"]:
        res["days_since_delivery"] = round(_days(parse_ts(o["delivery_date"]), n), 1)
    else:
        promised = parse_ts(o["placed_at"]) + timedelta(days=5)
        res["promised_by"] = iso(promised)
        res["days_past_promised"] = round(max(0.0, _days(promised, n)), 1)
    return res


def customer_history(customer_id):
    c = query("SELECT * FROM customers WHERE customer_id=?", (customer_id,), one=True)
    if not c:
        return {"error": f"customer {customer_id} not found"}
    orders = query("SELECT order_id,category,price,payment_status,delivery_status,delivery_date FROM orders "
                   "WHERE customer_id=? ORDER BY placed_at DESC", (customer_id,))
    tickets = query("SELECT ticket_id,order_id,text,status,created_at,intent,sentiment FROM tickets "
                    "WHERE customer_id=? ORDER BY created_at DESC", (customer_id,))
    refunds = query("SELECT order_id,amount,status,created_at FROM refunds WHERE order_id IN "
                    "(SELECT order_id FROM orders WHERE customer_id=?)", (customer_id,))
    return {"customer": c, "orders": orders, "tickets": tickets, "refunds": refunds,
            "order_count": len(orders), "ticket_count": len(tickets)}


def check_warranty(order_id, claim_date=None):
    o = get_order(order_id)
    if "error" in o:
        return o
    months = WARRANTY_MONTHS.get(o["category"], 0)
    if not o["delivery_date"]:
        return {"order_id": order_id, "covered": None, "reason": "order not delivered yet", "months": months}
    claim = parse_ts(claim_date) if claim_date else now()
    end = parse_ts(o["warranty_end_date"])
    covered = claim <= end
    return {"order_id": order_id, "category": o["category"], "warranty_months": months,
            "warranty_end_date": o["warranty_end_date"], "claim_date": iso(claim), "covered": covered,
            "days_over_warranty": 0 if covered else round(_days(end, claim), 1),
            "policy": [f"{HB} §4.1", f"{HB} §4.4" if covered else f"{HB} §4.5"]}


def check_refund_eligibility(ticket_id):
    """Rule engine for Handbook sections 3-7. Returns decision + checks + cited sections + escalation flags."""
    t = query("SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,), one=True)
    if not t:
        return {"error": f"ticket {ticket_id} not found"}
    cfg = get_config()
    res = {"ticket_id": ticket_id, "decision": "needs_more_info", "reason_type": "unclassified", "checks": [],
           "policy_sections": [], "missing": [], "alternatives": [], "refund_amount": None,
           "needs_manager_approval": False, "escalation": [], "notes": []}

    def chk(name, ok, detail):
        res["checks"].append({"check": name, "passed": ok, "detail": detail})

    def cite(*s):
        for x in s:
            lab = f"{HB} §{x}"
            if lab not in res["policy_sections"]:
                res["policy_sections"].append(lab)

    same_order = query("SELECT * FROM tickets WHERE order_id=? ORDER BY created_at", (t["order_id"],)) if t["order_id"] else []
    earlier = [x for x in same_order if x["ticket_id"] != ticket_id]
    all_text = " ".join([t["text"]] + [x["text"] for x in earlier])

    o = get_order(t["order_id"]) if t["order_id"] else {"error": "no order id"}
    has_order = "error" not in o
    refund_requested = t["intent"] in ("refund", "return")

    # ---- escalation triggers (Handbook 7) ----
    if len(same_order) >= 3:
        res["escalation"].append({"code": "E1", "reason": f"{len(same_order)} contacts about order {t['order_id']}"})
    if t["sentiment"] == "strongly_negative":
        res["escalation"].append({"code": "E2", "reason": "strongly negative tone"})
    if has_order and refund_requested and o["price"] > cfg["high_value_threshold"]:
        res["escalation"].append({"code": "E3", "reason": f"refund on order worth ₹{o['price']:,.0f} (> ₹{cfg['high_value_threshold']:,})"})
    if LEGAL_RE.search(t["text"]):
        res["escalation"].append({"code": "E4", "reason": "legal / chargeback / consumer-court mention"})
    if res["escalation"]:
        cite("7")

    if not t["order_id"]:
        chk("order linked", False, "ticket has no order id")
        res["missing"].append("order id")
        return res
    if not has_order:
        chk("order exists", False, f"order {t['order_id']} not found in order data")
        res["missing"].append("a valid order id")
        return res
    chk("order exists", True, f"{t['order_id']} ({o['category']}, ₹{o['price']:,.0f})")

    inc = query("SELECT * FROM incidents WHERE incident_id=?", (t["incident_id"],), one=True) if t["incident_id"] else None
    intent = t["intent"]

    # ---- payment failure (Handbook 6) ----
    if intent == "payment_failure":
        res["reason_type"] = "payment"
        cite("6.1", "6.3", "9.2")
        ps = o["payment_status"]
        chk("payment did not complete", ps in ("failed", "pending"), f"order payment status is '{ps}'")
        if inc and inc["status"] != "resolved":
            chk("linked to an active incident", True, f"incident #{inc['incident_id']} on {inc['service']} ({inc['issue']})")
            res["notes"].append("Use only the Manager-approved holding message; do not tell the customer to retry; do not state a cause.")
        res["notes"].append("No manual refund for a payment that never completed: the bank auto-reverses in 5-7 business days.")
        res["missing"].append("bank transaction reference / debit proof from the customer")
        res["decision"] = "needs_more_info"
        return _finish(res, cfg, o)

    # ---- warranty (Handbook 4) ----
    if intent == "warranty":
        res["reason_type"] = "warranty"
        w = check_warranty(o["order_id"], t["created_at"])
        if w.get("covered") is None:
            chk("order delivered", False, w.get("reason", ""))
            res["missing"].append("delivery confirmation")
            return res
        cite("4.1")
        chk("claim inside warranty period", w["covered"],
            f"warranty ({w['warranty_months']} months) ends {w['warranty_end_date'][:10]}; claim on {w['claim_date'][:10]}")
        if w["covered"]:
            cite("4.4", "4.3")
            res["decision"] = "eligible"
            res["alternatives"].append("Free repair or replacement (refund only if both fail).")
        else:
            cite("4.5")
            res["decision"] = "not_eligible"
            res["alternatives"].append("Paid repair at the KartNest Service Centre (inspection ₹299, waived if repair is accepted).")
            prior = query("SELECT COUNT(*) n FROM orders WHERE customer_id=? AND order_id<>?", (o["customer_id"], o["order_id"]), one=True)["n"]
            chk("customer has 2+ earlier orders (loyalty coupon)", prior >= 2, f"{prior} earlier orders")
            if prior >= 2:
                res["alternatives"].append("₹250 loyalty coupon towards the next purchase.")
            res["notes"].append("Do not promise a free exception; only a Support Manager can approve goodwill.")
        return _finish(res, cfg, o)

    # ---- delivery (Handbook 5) ----
    if intent == "delivery_delay":
        res["reason_type"] = "delivery"
        d = get_delivery_status(o["order_id"])
        if o["delivery_date"]:
            cite("5.3")
            chk("order shows as delivered", True, f"delivered {o['delivery_date'][:10]}")
            res["missing"].append("neighbour/building check result; carrier investigation needed")
        else:
            cite("5.1", "5.2")
            late = d.get("days_past_promised", 0)
            chk("5+ days past promised date", late >= 5, f"{late} days past promised date")
            if late >= 5:
                res["decision"] = "eligible"
                res["alternatives"].append("Cancel for full refund, or accept a ₹100 delay coupon.")
            else:
                res["decision"] = "not_eligible"
                res["notes"].append("1-4 days late: apologise and share tracking; no compensation (Handbook 5.1).")
        return _finish(res, cfg, o)

    # ---- return / refund (Handbook 3) ----
    if intent in ("refund", "return"):
        if not o["delivery_date"]:
            chk("order delivered", False, "order not delivered yet")
            res["missing"].append("delivery confirmation")
            return res
        first = parse_ts(same_order[0]["created_at"]) if same_order else now()
        days = round(_days(parse_ts(o["delivery_date"]), first), 1)
        cite("3.1", "3.6")
        if nlp.has_defect(all_text):
            res["reason_type"] = "damaged_or_defective"
            cite("3.2")
            chk("reported within 10 days of delivery", days <= 10, f"{days} days after delivery")
            has_ev = bool(EVIDENCE_RE.search(all_text)) or bool(earlier)
            chk("evidence provided (photo/video or documented repeat report)", has_ev,
                "evidence mentioned" if has_ev else "no photo/video mentioned")
            if days > 10:
                res["decision"] = "not_eligible"
                res["alternatives"].append("Check warranty options (Handbook 4).")
                cite("4.1")
            elif not has_ev:
                res["decision"] = "needs_more_info"
                res["missing"].append("photo or video of the damage")
            else:
                res["decision"] = "eligible"
                res["refund_amount"] = o["price"]
                res["alternatives"].append("Customer may choose a replacement instead of a refund.")
        else:
            res["reason_type"] = "change_of_mind"
            cite("3.3", "3.4")
            chk("within 7-day change-of-mind window", days <= 7, f"{days} days after delivery")
            if days > 7:
                res["decision"] = "not_eligible"
                res["alternatives"].append("Offer a ₹250 loyalty coupon only if a Support Manager approves goodwill.")
            elif o["category"] in ("electronics", "appliances"):
                res["decision"] = "needs_more_info"
                res["missing"].append("confirmation the item is unopened and sealed")
            else:
                res["decision"] = "eligible"
                res["refund_amount"] = max(0.0, o["price"] - 99)
                res["notes"].append("₹99 return shipping is deducted (Handbook 3.3).")
        return _finish(res, cfg, o)

    res["reason_type"] = "other"
    res["notes"].append("Intent is not a refund/return/warranty/delivery/payment case; handle manually.")
    res["missing"].append("clear description of the request")
    return res


def _finish(res, cfg, o):
    amt = res.get("refund_amount")
    if res["decision"] == "eligible" and amt:
        if cfg.get("refund_needs_approval", True):
            res["needs_manager_approval"] = True
            res["notes"].append("Every refund needs Support Manager approval before it is issued (Handbook 3.6).")
        elif amt > cfg["refund_limit"]:
            res["needs_manager_approval"] = True
            res["notes"].append(f"Refund ₹{amt:,.0f} is above the ₹{cfg['refund_limit']:,} agent limit (Handbook 3.6).")
    if res["escalation"]:
        res["needs_manager_approval"] = True
        res["notes"].append("Escalated ticket: any refund needs Support Manager approval (Handbook 7).")
    return res


def get_metrics(service, minutes=360):
    cfg = get_config()
    n = now()
    rows = query("SELECT * FROM metrics WHERE service=? AND timestamp>=? ORDER BY timestamp",
                 (service, iso(n - timedelta(minutes=minutes))))
    if not rows:
        return {"service": service, "has_data": False, "note": f"no metric points in the last {minutes} minutes"}
    errs = [r["error_rate_pct"] for r in rows if r["error_rate_pct"] is not None]
    streak = []
    for r in reversed(rows):
        if r["error_rate_pct"] is not None and r["error_rate_pct"] > cfg["error_rate_threshold"]:
            streak.append(r)
        else:
            break
    base = errs[:12]
    return {"service": service, "has_data": True, "points": len(rows), "latest": rows[-1],
            "last_point_age_min": round((n - parse_ts(rows[-1]["timestamp"])).total_seconds() / 60, 1),
            "peak_error_pct": max(errs) if errs else None,
            "baseline_error_pct": round(sum(base) / len(base), 2) if base else None,
            "points_above_threshold_now": len(streak),
            "spike_started_at": streak[-1]["timestamp"] if streak else None,
            "threshold_pct": cfg["error_rate_threshold"], "tail": rows[-6:]}


def get_heartbeats(service, minutes=120):
    cfg = get_config()
    n = now()
    last = query("SELECT timestamp FROM heartbeats WHERE service=? ORDER BY timestamp DESC LIMIT 1", (service,), one=True)
    if not last:
        return {"service": service, "has_data": False, "note": "no heartbeat ever received"}
    cnt = query("SELECT COUNT(*) n FROM heartbeats WHERE service=? AND timestamp>=?",
                (service, iso(n - timedelta(minutes=minutes))), one=True)["n"]
    gap = round((n - parse_ts(last["timestamp"])).total_seconds() / 60, 1)
    return {"service": service, "has_data": True, "last_heartbeat": last["timestamp"], "minutes_since_last": gap,
            "heartbeats_in_window": cnt, "window_minutes": minutes,
            "allowed_gap_minutes": cfg["heartbeat_gap_minutes"], "silent": gap > cfg["heartbeat_gap_minutes"]}


def recent_deployments(service=None, hours=24):
    n = now()
    sql, args = "SELECT * FROM deployments WHERE deployed_at>=?", [iso(n - timedelta(hours=hours))]
    if service:
        sql += " AND service=?"
        args.append(service)
    rows = query(sql + " ORDER BY deployed_at DESC", args)
    for r in rows:
        r["minutes_ago"] = round((n - parse_ts(r["deployed_at"])).total_seconds() / 60, 1)
    return {"deployments": rows}


def get_incident(incident_id):
    i = query("SELECT * FROM incidents WHERE incident_id=?", (incident_id,), one=True)
    if not i:
        return {"error": f"incident {incident_id} not found"}
    i["evidence"] = json.loads(i["evidence"]) if i["evidence"] else []
    i.pop("summary", None)
    return i


def ticket_cluster(incident_id):
    ts = query("SELECT ticket_id,customer_id,order_id,intent,sentiment,created_at,link_evidence FROM tickets "
               "WHERE incident_id=? ORDER BY created_at", (incident_id,))
    orders = sorted({t["order_id"] for t in ts if t["order_id"]})
    return {"incident_id": incident_id, "ticket_count": len(ts), "order_count": len(orders), "order_ids": orders,
            "first_ticket_at": ts[0]["created_at"] if ts else None, "tickets": ts}


def search_handbook(query_text, k=4):
    return {"results": rag.search(query_text, "handbook", k)}


def search_runbooks(query_text, k=4, group=None):
    return {"results": rag.search(query_text, "runbook", k, group or None)}


def get_policy_section(label):
    return rag.get_section(label) or {"error": f"section {label} not found"}
