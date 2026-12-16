"""Urgent tickets are shown first in the queue, including ones that were just created or imported."""
RANK = {"breached": 0, "near_breach": 1}


def key(t):
    return (t["status"] == "closed", t["priority"], RANK.get(t["sla"]["overall"], 2))


def test_queue_is_sorted_urgent_first(client, agent_h):
    rows = client.get("/api/tickets", headers=agent_h).json()
    assert rows and [key(t) for t in rows] == sorted(key(t) for t in rows)
    assert rows[0]["priority"] == min(t["priority"] for t in rows if t["status"] != "closed")


def test_new_urgent_ticket_appears_at_the_top(client, agent_h):
    # a calm ticket first, then an urgent payment failure
    client.post("/api/tickets", headers=agent_h, json={"customer_id": "C100", "order_id": "ORD-1001", "channel": "web", "text": "Please update my delivery address when you can."})
    r = client.post("/api/tickets", headers=agent_h, json={"customer_id": "C101", "order_id": None, "channel": "web",
                    "text": "URGENT!!! Money deducted but order failed. This is unacceptable, fix it now!"})
    assert r.status_code == 200
    new = r.json()["ticket"]
    rows = client.get("/api/tickets", headers=agent_h).json()
    ids = [t["ticket_id"] for t in rows]
    first_lower = next((i for i, t in enumerate(rows) if t["priority"] > new["priority"]), len(rows))
    assert ids.index(new["ticket_id"]) < first_lower  # inside the block of equally urgent tickets, ahead of every less urgent one
    assert [key(t) for t in rows] == sorted(key(t) for t in rows)


def test_import_keeps_urgent_first(client, agent_h):
    csv = "ticket_id,customer_id,channel,text,order_id,created_at\nT-ORD-1,C102,web,Urgent! Payment failed and money debited. Fix now!,ORD-1003,\n"
    assert client.post("/api/import/tickets?format=csv", headers=agent_h, content=csv).json()["accepted"] == 1
    rows = client.get("/api/tickets", headers=agent_h).json()
    assert [key(t) for t in rows] == sorted(key(t) for t in rows)
