"""FastAPI backend: REST API, role enforcement, imports, workflow endpoints. Serves the web UI from /static."""
import csv
import io
import json
import os
import secrets
import sys
import threading
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import BaseModel

from . import agent, db, incidents, llm, nlp
from .config import DOCS_DIR, ROOT
from .extract import list_documents
from .seed import hash_pw


@asynccontextmanager
async def lifespan(app):
    app.state.mcp = None
    if llm.enabled():
        threading.Thread(target=llm.warm_up, daemon=True).start()   # load the model while the server starts
    async with AsyncExitStack() as stack:
        try:
            params = StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_server"], env=dict(os.environ), cwd=str(ROOT))
            read, write = await stack.enter_async_context(stdio_client(params))
            session = await stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            app.state.mcp = session
        except Exception as e:  # app still works; AI endpoints return 503
            print(f"[mcp] could not start tool server: {e}")
        yield


app = FastAPI(title="KartNest Support & Incident Copilot", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=str(ROOT / "static")), name="static")


# ------------------------------------------------------------------ auth
def current_user(authorization: str = Header(default="")):
    token = authorization.replace("Bearer ", "").strip()
    row = db.query("SELECT u.username, u.role, u.name FROM sessions s JOIN users u ON u.username=s.username WHERE s.token=?",
                   (token,), one=True)
    if not row:
        raise HTTPException(401, "Not authenticated")
    return row


def require(*roles):
    def dep(user=Depends(current_user)):
        if user["role"] not in roles:
            raise HTTPException(403, f"Requires role: {' or '.join(roles)}")
        return user
    return dep


AGENT_OR_MGR = require("agent", "manager")
MANAGER = require("manager")


class Login(BaseModel):
    username: str
    password: str


@app.post("/api/login")
def login(body: Login):
    u = db.query("SELECT * FROM users WHERE username=?", (body.username,), one=True)
    if not u or hash_pw(body.password, u["salt"]) != u["pw_hash"]:
        raise HTTPException(401, "Invalid username or password")
    token = secrets.token_hex(24)
    db.execute("INSERT INTO sessions VALUES(?,?,?)", (token, u["username"], db.iso(db.now())))
    db.audit(u["username"], "login")
    return {"token": token, "username": u["username"], "role": u["role"], "name": u["name"]}


@app.get("/api/me")
def me(user=Depends(current_user)):
    return user


# ------------------------------------------------------------------ helpers
def sla_block(t):
    n = db.now()
    fr_lim, res_lim = nlp.SLA_LIMITS_MIN[t["priority"] or "P3"]
    created = db.parse_ts(t["created_at"])

    def state(limit, end):
        if end:
            el = (db.parse_ts(end) - created).total_seconds() / 60
            return {"limit_min": limit, "elapsed_min": round(el), "state": "met" if el <= limit else "breached_met_late"}
        el = (n - created).total_seconds() / 60
        s = "breached" if el >= limit else "near_breach" if el >= 0.8 * limit else "ok"
        return {"limit_min": limit, "elapsed_min": round(el), "remaining_min": round(limit - el), "state": s}

    out = {"first_response": state(fr_lim, t["first_response_at"]), "resolution": state(res_lim, t["resolved_at"])}
    if t["status"] == "closed":
        out["overall"] = "closed"
    else:
        sts = [out["first_response"]["state"], out["resolution"]["state"]]
        out["overall"] = "breached" if "breached" in sts else "near_breach" if "near_breach" in sts else "ok"
    return out


def banner_for(t):
    if t.get("incident_id"):
        i = db.query("SELECT * FROM incidents WHERE incident_id=?", (t["incident_id"],), one=True)
        if i:
            approved = i["message_status"] == "approved"
            return {"incident_id": i["incident_id"], "service": i["service"], "issue": i["issue"], "status": i["status"],
                    "holding_message": i["holding_message"] if approved else None,
                    "holding_message_status": i["message_status"],
                    "evidence": t.get("link_evidence")}
    if t.get("deployment_id"):
        return {"deployment_id": t["deployment_id"], "evidence": t.get("link_evidence"), "status": "deployment-correlated"}
    return None


def decorate(t):
    t = dict(t)
    t["sla"] = sla_block(t)
    t["banner"] = banner_for(t)
    return t


def urgent_first(tickets):
    """Queue order: open before closed, then priority (P1 first), then SLA breached/near-breach first, then newest.
    Python's sort is stable and the rows arrive newest-first, so equal tickets keep newest-first order."""
    sla_rank = {"breached": 0, "near_breach": 1}
    return sorted(tickets, key=lambda t: (t["status"] == "closed", t["priority"], sla_rank.get(t["sla"]["overall"], 2)))


def can_see(user, t):
    """Managers see every ticket. An agent sees unassigned tickets and the ones assigned to them."""
    return user["role"] == "manager" or not t.get("assigned_agent") or t["assigned_agent"] == user["username"]


def own_ticket(tid, user):
    """Load a ticket the caller may act on: 404 if it does not exist, 403 if it belongs to another agent."""
    t = db.query("SELECT * FROM tickets WHERE ticket_id=?", (tid,), one=True)
    if not t:
        raise HTTPException(404, "Ticket not found")
    if not can_see(user, t):
        raise HTTPException(403, "This ticket is assigned to another agent.")
    return t


def parse_ticket_row(r):
    """Validate one ticket record. Returns (clean_row, error, warnings). Never raises."""
    warnings = []
    if not isinstance(r, dict):
        return None, "record is not an object", warnings
    cust = str(r.get("customer_id") or "").strip()
    text = str(r.get("text") or "").strip()
    if not cust:
        return None, "missing customer_id", warnings
    if not db.query("SELECT 1 FROM customers WHERE customer_id=?", (cust,), one=True):
        return None, f"unknown customer_id '{cust}'", warnings
    if not text:
        return None, "missing text", warnings
    try:
        created = db.iso(db.parse_ts(r["created_at"])) if r.get("created_at") else db.iso(db.now())
    except Exception:
        return None, f"invalid created_at '{r.get('created_at')}'", warnings
    oid = str(r.get("order_id") or "").strip() or None
    if oid and not db.query("SELECT 1 FROM orders WHERE order_id=?", (oid,), one=True):
        warnings.append(f"order '{oid}' not found; ticket kept, needs a valid order id")
    tid = str(r.get("ticket_id") or "").strip() or f"T-{secrets.token_hex(3).upper()}"
    if db.query("SELECT 1 FROM tickets WHERE ticket_id=?", (tid,), one=True):
        return None, f"duplicate ticket_id '{tid}'", warnings
    return {"ticket_id": tid, "customer_id": cust, "text": text, "channel": str(r.get("channel") or "web"),
            "order_id": oid, "created_at": created}, None, warnings


def insert_ticket(row, actor):
    c = nlp.classify(row["text"], db.get_config()["low_confidence_threshold"])
    db.execute("INSERT INTO tickets(ticket_id,customer_id,channel,text,order_id,created_at,status,intent,urgency,sentiment,"
               "confidence,priority,manual_queue,unlinked) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,0)",
               (row["ticket_id"], row["customer_id"], row["channel"], row["text"], row["order_id"], row["created_at"], "open",
                c["intent"], c["urgency"], c["sentiment"], c["confidence"], c["priority"], c["manual_queue"]))
    db.audit(actor, "ticket_created", row["ticket_id"], c)


def read_records(raw, fmt):
    try:
        if fmt == "json":
            data = json.loads(raw)
            if isinstance(data, dict):
                data = data.get("records", [data])
            if not isinstance(data, list):
                raise ValueError("JSON must be a list of records")
            return data
        return list(csv.DictReader(io.StringIO(raw)))
    except Exception as e:
        raise HTTPException(400, f"Could not parse {fmt}: {e}")


def need_mcp(request):
    if request.app.state.mcp is None:
        raise HTTPException(503, "MCP tool server is not running; see server log.")
    return request.app.state.mcp


# ------------------------------------------------------------------ tickets
class TicketIn(BaseModel):
    customer_id: str
    text: str
    channel: str = "web"
    order_id: Optional[str] = None
    ticket_id: Optional[str] = None
    created_at: Optional[str] = None


@app.get("/api/tickets")
def list_tickets(status: str = "", user=Depends(AGENT_OR_MGR)):
    rows = db.query("SELECT * FROM tickets" + (" WHERE status=?" if status else "") + " ORDER BY created_at DESC", (status,) if status else ())
    out = [decorate(t) for t in rows if can_see(user, t)]
    return urgent_first(out)


@app.post("/api/tickets")
def create_ticket(body: TicketIn, user=Depends(AGENT_OR_MGR)):
    row, err, warns = parse_ticket_row(body.model_dump())
    if err:
        raise HTTPException(422, err)
    insert_ticket(row, user["username"])
    incidents.correlate_tickets()
    return {"ticket": decorate(db.query("SELECT * FROM tickets WHERE ticket_id=?", (row["ticket_id"],), one=True)), "warnings": warns}


@app.get("/api/tickets/{tid}")
def ticket_detail(tid: str, user=Depends(AGENT_OR_MGR)):
    t = own_ticket(tid, user)
    order = db.query("SELECT * FROM orders WHERE order_id=?", (t["order_id"],), one=True) if t["order_id"] else None
    if order:
        order["items"] = json.loads(order["items"])
    rec = db.query("SELECT payload FROM recommendations WHERE ticket_id=? ORDER BY id DESC LIMIT 1", (tid,), one=True)
    return {"ticket": decorate(t), "order": order,
            "customer": db.query("SELECT * FROM customers WHERE customer_id=?", (t["customer_id"],), one=True),
            "history": db.query("SELECT ticket_id,order_id,text,status,created_at,sentiment,assigned_agent FROM tickets WHERE customer_id=? AND ticket_id<>? "
                                "ORDER BY created_at DESC", (t["customer_id"], tid)),
            "recommendation": json.loads(rec["payload"]) if rec else None,
            "replies": db.query("SELECT * FROM replies WHERE ticket_id=? ORDER BY id", (tid,)),
            "approvals": db.query("SELECT * FROM approvals WHERE ticket_id=? ORDER BY id", (tid,)),
            "refunds": db.query("SELECT * FROM refunds WHERE ticket_id=? ORDER BY id", (tid,))}


@app.post("/api/tickets/{tid}/analyze")
async def analyze(tid: str, request: Request, user=Depends(AGENT_OR_MGR)):
    session = need_mcp(request)
    own_ticket(tid, user)
    rec = await agent.analyze_ticket(session, tid, user["username"])
    if "error" in rec:
        raise HTTPException(404, rec["error"])
    return rec


class ReplyIn(BaseModel):
    body: str


@app.post("/api/tickets/{tid}/reply")
def send_reply(tid: str, body: ReplyIn, user=Depends(AGENT_OR_MGR)):
    t = own_ticket(tid, user)
    if not body.body.strip():
        raise HTTPException(422, "Reply is empty")
    rec = db.query("SELECT payload FROM recommendations WHERE ticket_id=? ORDER BY id DESC LIMIT 1", (tid,), one=True)
    draft = json.loads(rec["payload"])["draft_reply"] if rec else None
    if t["incident_id"]:
        inc = db.query("SELECT message_status FROM incidents WHERE incident_id=?", (t["incident_id"],), one=True)
        if inc and inc["message_status"] != "approved" and user["role"] != "manager":
            raise HTTPException(409, "This ticket is linked to an incident whose holding message is not yet approved by a Support Manager.")
    n = db.iso(db.now())
    db.execute("INSERT INTO replies(ticket_id,body,draft_body,sent_by,sent_at) VALUES(?,?,?,?,?)", (tid, body.body, draft, user["username"], n))
    db.execute("UPDATE tickets SET first_response_at=COALESCE(first_response_at, ?), status='waiting_customer' WHERE ticket_id=?", (n, tid))
    db.audit(user["username"], "reply_sent", tid, {"edited_from_draft": draft is not None and draft.strip() != body.body.strip(), "ai_draft": draft})
    return {"ok": True, "sent_at": n}


class AssignIn(BaseModel):
    agent: Optional[str] = None   # username, or null/empty to unassign


@app.get("/api/agents")
def list_agents(user=Depends(AGENT_OR_MGR)):
    return db.query("SELECT username, name FROM users WHERE role='agent' ORDER BY name")


@app.post("/api/tickets/{tid}/assign")
def assign_ticket(tid: str, body: AssignIn, user=Depends(AGENT_OR_MGR)):
    """Managers assign to any agent. An agent can take an unassigned ticket or release their own, nothing else."""
    t = own_ticket(tid, user)          # an agent cannot touch a ticket that belongs to someone else (403)
    if t["status"] == "closed":
        raise HTTPException(409, "A closed ticket cannot be reassigned")
    target = (body.agent or "").strip() or None
    if target and not db.query("SELECT 1 FROM users WHERE username=? AND role='agent'", (target,), one=True):
        raise HTTPException(422, f"'{target}' is not a Support Agent")
    if user["role"] == "agent" and target and target != user["username"]:
        raise HTTPException(403, "Agents can only assign a ticket to themselves. Ask a Support Manager to reassign.")
    cur = t["assigned_agent"]
    db.execute("UPDATE tickets SET assigned_agent=? WHERE ticket_id=?", (target, tid))
    db.audit(user["username"], "ticket_assigned", tid, {"from": cur, "to": target})
    return {"ok": True, "assigned_agent": target}


@app.post("/api/tickets/{tid}/close")
def close_ticket(tid: str, user=Depends(AGENT_OR_MGR)):
    own_ticket(tid, user)
    n = db.iso(db.now())
    db.execute("UPDATE tickets SET status='closed', resolved_at=COALESCE(resolved_at, ?) WHERE ticket_id=?", (n, tid))
    db.audit(user["username"], "ticket_closed", tid)
    return {"ok": True}


class RefundIn(BaseModel):
    amount: float
    note: str = ""
    manual: bool = False     # True = ask without a saved AI analysis (e.g. the tool server is down); needs a note


@app.post("/api/tickets/{tid}/refund")
def request_refund(tid: str, body: RefundIn, user=Depends(AGENT_OR_MGR)):
    t = own_ticket(tid, user)
    rec = db.query("SELECT payload FROM recommendations WHERE ticket_id=? ORDER BY id DESC LIMIT 1", (tid,), one=True)
    if not t["order_id"]:
        raise HTTPException(404, "Ticket or order not found")
    note = (body.note or "").strip()
    manual = rec is None
    if manual:
        # No saved analysis: the eligibility checks were NOT run. Allowed only as an explicit, explained request.
        if not body.manual:
            raise HTTPException(409, "Run the AI analysis first so the eligibility checks are recorded, or send a manual refund request with a note.")
        if len(note) < 10:
            raise HTTPException(422, "A manual refund request needs a note (at least 10 characters) explaining why it is being made without an AI analysis.")
    r = None if manual else json.loads(rec["payload"])
    order = db.query("SELECT * FROM orders WHERE order_id=?", (t["order_id"],), one=True)
    if body.amount <= 0 or body.amount > order["price"]:
        raise HTTPException(422, f"Amount must be between 0 and the order value (₹{order['price']:,.0f})")
    if not manual and r["decision"] != "eligible" and user["role"] != "manager":
        raise HTTPException(403, "Ticket is not eligible; only a Support Manager can approve a goodwill refund.")
    cfg = db.get_config()
    mode = "manual" if manual else "ai"
    if user["role"] != "manager" and (manual or cfg.get("refund_needs_approval", True) or body.amount > cfg["refund_limit"] or r["needs_manager_approval"]):
        aid = db.execute("INSERT INTO approvals(kind,ticket_id,amount,status,requested_by,requested_at,note,analysis_mode) VALUES(?,?,?,?,?,?,?,?)",
                         ("refund", tid, body.amount, "pending", user["username"], db.iso(db.now()), note or body.note, mode))
        db.audit(user["username"], "refund_approval_requested", tid, {"amount": body.amount, "approval_id": aid, "analysis_mode": mode, "note": note if manual else None})
        return {"status": "pending_approval", "approval_id": aid, "analysis_mode": mode}
    db.execute("INSERT INTO refunds(order_id,ticket_id,amount,status,created_at) VALUES(?,?,?,?,?)",
               (t["order_id"], tid, body.amount, "issued (simulated)", db.iso(db.now())))
    db.audit(user["username"], "refund_issued", tid, {"amount": body.amount, "analysis_mode": mode, "note": note if manual else None})
    return {"status": "issued", "analysis_mode": mode}


@app.post("/api/tickets/{tid}/escalate")
def escalate(tid: str, user=Depends(AGENT_OR_MGR)):
    own_ticket(tid, user)
    aid = db.execute("INSERT INTO approvals(kind,ticket_id,status,requested_by,requested_at) VALUES(?,?,?,?,?)",
                     ("escalation", tid, "pending", user["username"], db.iso(db.now())))
    db.execute("UPDATE tickets SET status='escalated' WHERE ticket_id=?", (tid,))
    db.audit(user["username"], "escalation_requested", tid, {"approval_id": aid})
    return {"status": "pending", "approval_id": aid}


@app.get("/api/approvals")
def approvals(status: str = "pending", user=Depends(MANAGER)):
    return db.query("SELECT * FROM approvals WHERE status=? ORDER BY id DESC", (status,))


class Decision(BaseModel):
    approve: bool
    note: str = ""


@app.post("/api/approvals/{aid}/decide")
def decide(aid: int, body: Decision, user=Depends(MANAGER)):
    a = db.query("SELECT * FROM approvals WHERE id=?", (aid,), one=True)
    if not a or a["status"] != "pending":
        raise HTTPException(404, "Pending approval not found")
    db.execute("UPDATE approvals SET status=?, decided_by=?, decided_at=?, note=? WHERE id=?",
               ("approved" if body.approve else "rejected", user["username"], db.iso(db.now()), body.note, aid))
    if a["kind"] == "refund" and body.approve:
        t = db.query("SELECT order_id FROM tickets WHERE ticket_id=?", (a["ticket_id"],), one=True)
        db.execute("INSERT INTO refunds(order_id,ticket_id,amount,status,created_at) VALUES(?,?,?,?,?)",
                   (t["order_id"], a["ticket_id"], a["amount"], "issued (simulated)", db.iso(db.now())))
    db.audit(user["username"], f"{a['kind']}_{'approved' if body.approve else 'rejected'}", a["ticket_id"], {"approval_id": aid, "note": body.note})
    return {"ok": True}


# ------------------------------------------------------------------ monitoring ingest
def ingest(kind, rows):
    ok, rejected = 0, []
    for i, r in enumerate(rows):
        try:
            if not isinstance(r, dict):
                raise ValueError("record is not an object")
            svc = str(r.get("service") or "").strip()
            if not svc:
                raise ValueError("missing service")
            if kind == "metrics":
                ts = db.iso(db.parse_ts(r.get("timestamp")))
                er = float(r["error_rate_pct"]) if r.get("error_rate_pct") not in (None, "") else None
                if er is None or not 0 <= er <= 100:
                    raise ValueError("error_rate_pct missing or outside 0-100")
                lat = float(r["latency_ms"]) if r.get("latency_ms") not in (None, "") else None
                db.execute("INSERT OR REPLACE INTO metrics VALUES(?,?,?,?,?)", (svc, ts, er, lat, int(r.get("requests") or 0)))
            elif kind == "heartbeats":
                ts = db.iso(db.parse_ts(r.get("timestamp")))
                db.execute("INSERT OR REPLACE INTO heartbeats VALUES(?,?,?)", (svc, ts, str(r.get("status") or "up")))
            elif kind == "deployments":
                did, ver = str(r.get("deployment_id") or "").strip(), str(r.get("version") or "").strip()
                if not did or not ver:
                    raise ValueError("missing deployment_id or version")
                db.execute("INSERT OR REPLACE INTO deployments VALUES(?,?,?,?,?)",
                           (did, svc, ver, db.iso(db.parse_ts(r.get("deployed_at"))), str(r.get("owner") or "")))
            ok += 1
        except Exception as e:
            rejected.append({"row": i + 1, "reason": str(e)})
    return {"accepted": ok, "rejected": rejected}


@app.post("/api/monitoring/{kind}")
async def post_monitoring(kind: str, request: Request, user=Depends(AGENT_OR_MGR)):
    if kind not in ("metrics", "heartbeats", "deployments"):
        raise HTTPException(404, "Unknown resource")
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(400, "Body must be JSON")
    rows = body if isinstance(body, list) else [body]
    res = ingest(kind, rows)
    res["detection"] = incidents.run_all()
    return res


@app.post("/api/import/{kind}")
async def import_file(kind: str, request: Request, format: str = "json", user=Depends(AGENT_OR_MGR)):
    """Import a CSV/JSON file body. kind: tickets | metrics | heartbeats | deployments."""
    if kind not in ("tickets", "metrics", "heartbeats", "deployments") or format not in ("csv", "json"):
        raise HTTPException(400, "kind must be tickets|metrics|heartbeats|deployments and format csv|json")
    raw = (await request.body()).decode("utf-8-sig", errors="replace")
    records = read_records(raw, format)
    if kind != "tickets":
        res = ingest(kind, records)
        res["detection"] = incidents.run_all()
        return res
    ok, rejected, warnings = 0, [], []
    for i, r in enumerate(records):
        row, err, w = parse_ticket_row(r)
        warnings += [{"row": i + 1, "warning": x} for x in w]
        if err:
            rejected.append({"row": i + 1, "reason": err})
            continue
        insert_ticket(row, user["username"])
        ok += 1
    incidents.correlate_tickets()
    db.audit(user["username"], "tickets_imported", "", {"accepted": ok, "rejected": len(rejected)})
    return {"accepted": ok, "rejected": rejected, "warnings": warnings}


# ------------------------------------------------------------------ incidents
@app.post("/api/detect")
def detect(user=Depends(AGENT_OR_MGR)):
    return incidents.run_all()


def incident_view(i):
    i = dict(i)
    i["evidence"] = json.loads(i["evidence"]) if i["evidence"] else []
    i["summary"] = json.loads(i["summary"]) if i["summary"] else None
    i["impact"] = incidents.impact(i["incident_id"])
    return i


@app.get("/api/incidents")
def list_incidents(user=Depends(AGENT_OR_MGR)):
    rows = db.query("SELECT * FROM incidents ORDER BY (status='resolved'), started_at DESC")
    for r in rows:
        r.pop("summary", None)
    out = []
    for r in rows:
        r["evidence"] = json.loads(r["evidence"]) if r["evidence"] else []
        r["impact"] = incidents.impact(r["incident_id"])
        out.append(r)
    return out


@app.get("/api/incidents/{iid}")
def incident_detail(iid: int, user=Depends(AGENT_OR_MGR)):
    i = db.query("SELECT * FROM incidents WHERE incident_id=?", (iid,), one=True)
    if not i:
        raise HTTPException(404, "Incident not found")
    v = incident_view(i)
    v["deployment"] = (db.query("SELECT * FROM deployments WHERE deployment_id=?", (i["deployment_id"],), one=True)
                       if i["deployment_id"] else None)
    linked = db.query("SELECT ticket_id,customer_id,order_id,intent,sentiment,created_at,status,link_evidence,assigned_agent FROM tickets "
                      "WHERE incident_id=? ORDER BY created_at", (iid,))
    v["tickets"] = [t for t in linked if can_see(user, t)]
    v["hidden_tickets"] = len(linked) - len(v["tickets"])     # linked tickets that belong to other agents
    return v


@app.post("/api/incidents/{iid}/summarize")
async def summarize(iid: int, request: Request, user=Depends(AGENT_OR_MGR)):
    session = need_mcp(request)
    res = await agent.summarize_incident(session, iid, user["username"])
    if "error" in res:
        raise HTTPException(404, res["error"])
    return res


class MessageIn(BaseModel):
    text: Optional[str] = None


@app.post("/api/incidents/{iid}/message/approve")
def approve_message(iid: int, body: MessageIn, user=Depends(MANAGER)):
    i = db.query("SELECT * FROM incidents WHERE incident_id=?", (iid,), one=True)
    if not i:
        raise HTTPException(404, "Incident not found")
    text = (body.text or i["holding_message"] or "").strip()
    if not text:
        raise HTTPException(422, "Message is empty")
    db.execute("UPDATE incidents SET holding_message=?, message_status='approved' WHERE incident_id=?", (text, iid))
    db.audit(user["username"], "incident_message_approved", iid, {"edited": text != i["holding_message"], "text": text})
    return {"ok": True}


class ResolveIn(BaseModel):
    note: str


@app.post("/api/incidents/{iid}/resolve")
def resolve(iid: int, body: ResolveIn, user=Depends(MANAGER)):
    if not body.note.strip():
        raise HTTPException(422, "A resolution note is required")
    i = db.query("SELECT 1 FROM incidents WHERE incident_id=?", (iid,), one=True)
    if not i:
        raise HTTPException(404, "Incident not found")
    db.execute("UPDATE incidents SET status='resolved', resolved_note=?, resolved_at=?, resolved_by=? WHERE incident_id=?",
               (body.note, db.iso(db.now()), user["username"], iid))
    db.audit(user["username"], "incident_resolved", iid, {"note": body.note})
    return {"ok": True}


@app.post("/api/incidents/{iid}/unlink/{tid}")
def unlink(iid: int, tid: str, user=Depends(AGENT_OR_MGR)):
    own_ticket(tid, user)
    if not incidents.unlink_ticket(tid, user["username"]):
        raise HTTPException(404, "Ticket is not linked")
    return {"ok": True}


# ------------------------------------------------------------------ misc
@app.get("/api/audit")
def audit_log(limit: int = 200, user=Depends(MANAGER)):
    return db.query("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,))


@app.get("/api/overview")
def overview(user=Depends(AGENT_OR_MGR)):
    """Read-only dashboard data from existing monitoring and incident records."""
    services = [r["service"] for r in db.query("SELECT service FROM metrics UNION SELECT service FROM heartbeats ORDER BY service")]
    cfg = db.get_config()
    out = []
    for service in services:
        metrics = db.query("SELECT timestamp,error_rate_pct,latency_ms,requests FROM metrics WHERE service=? ORDER BY timestamp DESC LIMIT 60", (service,))
        metrics.reverse()
        heartbeat = db.query("SELECT timestamp,status FROM heartbeats WHERE service=? ORDER BY timestamp DESC LIMIT 1", (service,), one=True)
        out.append({"service": service, "metrics": metrics, "heartbeat": heartbeat,
                    "latest_error_rate_pct": metrics[-1]["error_rate_pct"] if metrics else None,
                    "latest_latency_ms": metrics[-1]["latency_ms"] if metrics else None})
    deployments = db.query("SELECT deployment_id,service,version,deployed_at,owner FROM deployments ORDER BY deployed_at")
    sentiments = db.query("SELECT t.incident_id,t.sentiment,COUNT(*) AS count FROM tickets t WHERE t.incident_id IS NOT NULL GROUP BY t.incident_id,t.sentiment ORDER BY t.incident_id")
    return {"services": out, "deployments": deployments, "sentiment": sentiments,
            "heartbeat_gap_minutes": cfg.get("heartbeat_gap_minutes", 5),
            "clock_now": db.iso(db.now()), "clock_mode": cfg.get("clock_mode", "real")}     # the app's own clock (frozen in demo mode); the UI must not use the browser clock


@app.get("/api/status")
async def status(request: Request, user=Depends(AGENT_OR_MGR)):
    emb = None
    if request.app.state.mcp:
        r = await request.app.state.mcp.call_tool("search_handbook", {"query": "refund", "k": 1})
        emb = "ok" if r.content else "error"
    from .config import EMBED_BACKEND
    return {"mcp_running": request.app.state.mcp is not None, "retrieval": emb, "embed_backend_setting": EMBED_BACKEND,
            "generation": llm.label(), "config": db.get_config(), "clock_now": db.iso(db.now()),
            "documents": list_documents(DOCS_DIR)}


@app.put("/api/config")
async def update_config(request: Request, user=Depends(MANAGER)):
    body = await request.json()
    allowed = set(db.get_config()) - {"demo_now"}
    for k, v in body.items():
        if k in allowed:
            db.set_config(k, v)
    db.audit(user["username"], "config_updated", "", body)
    return db.get_config()


@app.get("/api/rag/search")
async def rag_search(q: str, kind: str = "handbook", request: Request = None, user=Depends(AGENT_OR_MGR)):
    session = need_mcp(request)
    tool = "search_handbook" if kind == "handbook" else "search_runbooks"
    r = await session.call_tool(tool, {"query": q, "k": 4})
    return json.loads(r.content[0].text)


@app.get("/")
def index():
    return FileResponse(str(ROOT / "static" / "index.html"))
