"""Agent workflow. The agent calls application tools ONLY through the MCP session and produces a structured
recommendation / incident summary with a visible tool-call record. It never sends, refunds, publishes or deploys."""
import asyncio
import time
import json
import re

from . import llm
from .db import audit, execute, get_config, iso, now, query

SIGN = "Warm regards,\nKartNest Support"
HB = "KN-SUP-HB-001"
RB = "KN-ENG-RB-001"
SERVICE_GROUP = {"checkout-service": "RB-1", "payment-gateway": "RB-2", "order-tracking": "RB-3"}


async def call(session, name, args, log):
    res = await session.call_tool(name, args)
    text = res.content[0].text if res.content else "{}"
    try:
        data = json.loads(text)
    except Exception:
        data = {"error": text}
    ok = not res.isError and not (isinstance(data, dict) and "error" in data)
    log.append({"tool": name, "args": args, "ok": ok, "result_preview": text[:160]})
    return data


# --------------------------------------------------------------------------- ticket recommendation
def _first(name):
    return (name or "there").split()[0]


def draft_reply(t, cust, order, elig, incident, warr):
    first = _first(cust.get("name") if cust else "")
    item = order["items"][0]["name"] if order and order.get("items") else "item"
    rt, dec = elig.get("reason_type"), elig.get("decision")
    esc = elig.get("escalation", [])
    if incident and incident["status"] != "resolved" and incident.get("holding_message"):
        return (f"Hi {first},\n\nThank you for contacting KartNest, and I'm sorry for the trouble with your order. "
                f"{incident['holding_message']}\n\n{SIGN}")
    if esc:
        return (f"Hi {first},\n\nI'm truly sorry that this has not been resolved yet, especially after you have contacted us "
                f"more than once. I have passed your case to our Support Manager, who will review it personally and reply "
                f"within 2 hours. Your earlier conversations are attached to the case, so you will not need to repeat yourself.\n\n{SIGN}")
    if rt == "damaged_or_defective" and dec == "eligible":
        amt = elig.get("refund_amount") or 0
        appr = (" Our Support Manager confirms every refund, and we will update you as soon as it is approved."
                if elig.get("needs_manager_approval") else "")
        return (f"Hi {first},\n\nThank you for contacting KartNest, and I'm sorry your {item} arrived damaged. Your claim is "
                f"covered, as it was reported within 10 days of delivery. You can choose a replacement, or a full refund of "
                f"₹{amt:,.0f} to your original payment method (5 to 7 business days). Return shipping is free.{appr} "
                f"Just reply with your choice and we will take it from there.\n\n{SIGN}")
    if rt == "warranty" and dec == "not_eligible":
        extra = ("\n- A ₹250 loyalty coupon towards your next order" if any("coupon" in a for a in elig["alternatives"]) else "")
        return (f"Hi {first},\n\nThank you for contacting KartNest, and I'm sorry your {item} has stopped working. Its "
                f"{warr.get('warranty_months', '')}-month warranty ended on {str(warr.get('warranty_end_date', ''))[:10]}, so I'm "
                f"not able to arrange a free repair or replacement. Here is what we can do:\n"
                f"- A paid repair at our KartNest Service Centre (inspection fee ₹299, waived if you go ahead with the repair){extra}\n"
                f"Would you like me to book the repair for you?\n\n{SIGN}")
    if rt == "warranty" and dec == "eligible":
        return (f"Hi {first},\n\nThank you for contacting KartNest, and I'm sorry your {item} is not working. It is still under "
                f"warranty, so we will arrange a free repair or replacement. Please reply with your preferred option.\n\n{SIGN}")
    if rt == "payment":
        return (f"Hi {first},\n\nThank you for contacting KartNest. I can see the payment for your order did not complete. If money "
                f"was deducted, your bank reverses it automatically within 5 to 7 business days, and there is no need to pay again. "
                f"Could you share the transaction reference from your bank message so we can track it?\n\n{SIGN}")
    if rt == "delivery":
        return (f"Hi {first},\n\nThank you for contacting KartNest, and I'm sorry about the wait. I am checking the latest tracking "
                f"status for your order and will update you with the next step shortly.\n\n{SIGN}")
    need = "; ".join(elig.get("missing", [])) or "a few more details"
    return (f"Hi {first},\n\nThank you for contacting KartNest. To help you quickly, could you please share {need}?\n\n{SIGN}")


async def analyze_ticket(session, ticket_id, actor):
    log = []
    t = await call(session, "get_ticket", {"ticket_id": ticket_id}, log)
    if "error" in t:
        return {"error": t["error"]}
    order = deliv = warr = None
    if t.get("order_id"):
        order = await call(session, "get_order", {"order_id": t["order_id"]}, log)
        if "error" in order:
            order = None
        else:
            deliv = await call(session, "get_delivery_status", {"order_id": t["order_id"]}, log)
            if t["intent"] == "warranty":
                warr = await call(session, "check_warranty", {"order_id": t["order_id"], "claim_date": t["created_at"]}, log)
    hist = await call(session, "customer_history", {"customer_id": t["customer_id"]}, log)
    elig = await call(session, "check_refund_eligibility", {"ticket_id": ticket_id}, log)
    incident = cluster = None
    if t.get("incident_id"):
        incident = await call(session, "get_incident", {"incident_id": t["incident_id"]}, log)
        cluster = await call(session, "ticket_cluster", {"incident_id": t["incident_id"]}, log)

    q = f"{t['intent'].replace('_', ' ')} {elig.get('reason_type', '').replace('_', ' ')} {t['text']}"[:240]
    retrieved = (await call(session, "search_handbook", {"query": q, "k": 4}, log)).get("results", [])
    citations = []
    for lab in elig.get("policy_sections", []):
        sec = await call(session, "get_policy_section", {"label": lab}, log)
        if "error" not in sec:
            citations.append({"label": lab, "title": sec["title"], "text": sec["text"]})

    cust = hist.get("customer") if isinstance(hist, dict) else None
    reply = draft_reply(t, cust, order, elig, incident, warr or {})
    gen_by = "deterministic-fallback"
    reasoning = [f"{c['check']}: {'PASS' if c['passed'] else 'FAIL'} - {c['detail']}" for c in elig.get("checks", [])] + elig.get("notes", [])
    if llm.enabled():
        facts = json.dumps({"ticket": t["text"], "eligibility": elig, "policy": [c["text"] for c in citations]}, default=str)
        t0 = time.perf_counter()
        better = await asyncio.to_thread(llm.generate, "Rewrite this customer reply so it is warm, plain and concise. Keep every fact, amount and date "
                              "exactly; add no promises.\n\nFACTS:\n" + facts + "\n\nDRAFT:\n" + reply)
        print(f"[analyze] language-model step took {time.perf_counter() - t0:.1f}s ({'used' if better else 'timed out or failed, template draft used'})")
        if better:
            reply, gen_by = better, llm.label()

    conf = t["confidence"] * (0.8 if elig.get("missing") else 1.0)
    banner_status = None
    if incident and incident["status"] != "resolved":
        banner_status = incident["message_status"]
    rec = {
        "ticket_id": ticket_id, "generated_at": iso(now()), "generated_by": gen_by,
        "classification": {k: t[k] for k in ("intent", "urgency", "sentiment", "confidence", "priority", "manual_queue")},
        "decision": elig.get("decision"), "reason_type": elig.get("reason_type"), "reasoning": reasoning,
        "checks": elig.get("checks", []), "alternatives": elig.get("alternatives", []), "missing": elig.get("missing", []),
        "escalation": elig.get("escalation", []), "needs_manager_approval": elig.get("needs_manager_approval", False),
        "refund_amount": elig.get("refund_amount"), "citations": citations,
        "retrieved_passages": [{"label": r["label"], "score": r["score"], "snippet": r["text"][:220]} for r in retrieved],
        "draft_reply": reply, "confidence": round(conf, 2),
        "confidence_label": "high" if conf >= 0.8 else "medium" if conf >= 0.6 else "low",
        "history": {"orders": hist.get("order_count"), "tickets": hist.get("ticket_count"),
                    "earlier_tickets": [x for x in hist.get("tickets", []) if x["ticket_id"] != ticket_id][:6]},
        "incident": ({"incident_id": incident["incident_id"], "service": incident["service"], "status": incident["status"],
                      "linked_tickets": cluster and cluster["ticket_count"], "holding_message_status": banner_status}
                     if incident else None),
        "reply_warning": ("Holding message not yet approved by a Support Manager; do not send it as-is."
                          if banner_status == "draft" else None),
        "next_steps": ["Agent reviews the draft, edits if needed and sends it.",
                       "Manager approval is required before any refund is issued." if elig.get("needs_manager_approval") else
                       "No manager approval needed for this action."],
        "tool_calls": log,
        "disclaimer": "AI recommendation. A person decides and acts; the assistant sends and refunds nothing.",
    }
    execute("INSERT INTO recommendations(ticket_id,created_at,created_by,payload) VALUES(?,?,?,?)",
            (ticket_id, iso(now()), actor, json.dumps(rec, default=str)))
    audit(actor, "ai_recommendation", ticket_id, {"decision": rec["decision"], "generated_by": gen_by, "tools": [x["tool"] for x in log]})
    return rec


# --------------------------------------------------------------------------- incident summary
def _numbered(text):
    return [re.sub(r"^\d+\.\s*", "", l).strip() for l in text.splitlines() if re.match(r"^\d+\.\s", l.strip())]


def _quote(text):
    return " ".join(l.lstrip("> ").strip() for l in text.splitlines() if l.strip().startswith(">"))


async def summarize_incident(session, incident_id, actor):
    log = []
    inc = await call(session, "get_incident", {"incident_id": incident_id}, log)
    if "error" in inc:
        return {"error": inc["error"]}
    svc, issue = inc["service"], inc["issue"]
    metrics = await call(session, "get_metrics", {"service": svc}, log)
    hb = await call(session, "get_heartbeats", {"service": svc}, log)
    deps = (await call(session, "recent_deployments", {"service": svc, "hours": 24}, log)).get("deployments", [])
    cluster = await call(session, "ticket_cluster", {"incident_id": incident_id}, log)
    group = SERVICE_GROUP.get(svc, "")
    rbs = (await call(session, "search_runbooks", {"query": f"{svc} {issue.replace('_', ' ')} symptoms checks steps", "k": 7, "group": group}, log)).get("results", [])
    pick = lambda word: next((r for r in rbs if word in r["title"].lower()), None)
    steps, checks, tmpl, past = pick("steps"), pick("checks"), pick("customer message"), pick("past incident")

    linked = next((d for d in deps if d["deployment_id"] == inc.get("deployment_id")), None)
    evidence = list(inc.get("evidence", []))
    missing, next_checks = [], []
    if metrics.get("has_data"):
        evidence.append(f"Latest error rate {metrics['latest']['error_rate_pct']}% vs baseline {metrics['baseline_error_pct']}% "
                        f"(peak {metrics['peak_error_pct']}%).")
    else:
        missing.append("error-rate metrics (none received recently)")
    if hb.get("has_data"):
        evidence.append(f"Last heartbeat {hb['last_heartbeat']} ({hb['minutes_since_last']} min ago).")
    if cluster["ticket_count"]:
        evidence.append(f"{cluster['ticket_count']} customer tickets across {cluster['order_count']} orders are linked.")

    if issue == "error_spike" and linked and cluster["ticket_count"] >= get_config()["surge_ticket_count"]:
        cause = (f"Likely related to deployment {linked['deployment_id']} ({svc} {linked['version']}), released "
                 f"{round(linked['minutes_ago'])} min ago, shortly before errors rose. This is a correlation, not a confirmed cause.")
        conf = 0.80
        missing += ["error-code breakdown (e.g. signature vs timeout vs bank decline)", "reconciliation list of debited-but-failed orders"]
        next_checks = ["Engineer confirms the error-code breakdown for this service.", "Release owner decides on rollback."]
    elif issue == "error_spike":
        cause = "Error rate is elevated but no recent deployment is linked; the cause is not established."
        conf = 0.50
        missing += ["recent change history", "error-code breakdown", "dependency status"]
    else:
        cause = ("Not determined. The service has stopped sending heartbeats and metrics, and this data cannot tell a crash "
                 "from a network problem or a failed monitoring agent. No deployment is linked to this incident.")
        conf = 0.35
        missing += ["process / host health", "monitoring-agent status", "carrier webhook queue depth", "service logs"]
        next_checks = ["On-call engineer checks that the process and host are up.", "Check the monitoring agent and heartbeat endpoint.",
                       "Check queue depth for unconsumed events."]
    if checks:
        next_checks += [f"{c}" for c in _numbered(checks["text"])[:4]]

    runbook_steps = ([{"citation": steps["label"], "step": s} for s in _numbered(steps["text"])] if steps else [])
    customer_msg = _quote(tmpl["text"]).replace("{next_update_time}", "[time]") if tmpl else inc.get("holding_message", "")
    summary = {
        "incident_id": incident_id, "generated_at": iso(now()), "generated_by": llm.label(), "service": svc, "issue": issue,
        "suspected_cause": cause, "confidence": conf, "confidence_label": "high" if conf >= 0.8 else "medium" if conf >= 0.5 else "low",
        "evidence": evidence, "affected": {"tickets": cluster["ticket_count"], "orders": cluster["order_count"], "order_ids": cluster["order_ids"]},
        "missing_data": missing, "next_checks": next_checks,
        "recommended_runbook_steps": runbook_steps,
        "runbook_note": "Recommendations only. Engineers perform restarts, rollbacks and deployments.",
        "past_incident_example": ({"citation": past["label"], "text": past["text"]} if past else None),
        "draft_customer_message": customer_msg, "message_status": "draft - needs Support Manager approval",
        "retrieved_sections": [{"label": r["label"], "score": r["score"]} for r in rbs],
        "tool_calls": log,
    }
    if llm.enabled():
        nar = await asyncio.to_thread(llm.generate, "Write a 4-sentence incident summary for a support manager using only these facts:\n" + json.dumps(summary, default=str))
        if nar:
            summary["narrative"] = nar
    execute("UPDATE incidents SET summary=? WHERE incident_id=?", (json.dumps(summary, default=str), incident_id))
    audit(actor, "ai_incident_summary", incident_id, {"confidence": conf, "generated_by": summary["generated_by"]})
    return summary
