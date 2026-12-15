"""Generate synthetic seed data for the KartNest Support & Incident Copilot.

Usage: python scripts/generate_seed_data.py [--out data/seed] [--now 2026-12-15T10:00:00]
All timestamps are relative to NOW so the demo scenarios always sit "just happened".
Output: users, orders, tickets, deployments, metrics, heartbeats (JSON) and a small
malformed tickets CSV for negative import tests.
"""
import argparse, csv, json, random
from datetime import datetime, timedelta, timezone
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--out", default="data/seed")
ap.add_argument("--now", default=None)
args = ap.parse_args()
NOW = (datetime.fromisoformat(args.now).replace(tzinfo=timezone.utc) if args.now
       else datetime.now(timezone.utc).replace(second=0, microsecond=0))
rng = random.Random(42)
iso = lambda d: d.isoformat().replace("+00:00", "Z")
ago = lambda **k: NOW - timedelta(**k)
out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
dump = lambda name, obj: (out / name).write_text(json.dumps(obj, indent=2))

# ---------- users (demo-only passwords; the app must hash them on load) ----------
users = [
    {"username": "agent1", "password": "agent123", "role": "agent", "name": "Asha Rao"},
    {"username": "agent2", "password": "agent123", "role": "agent", "name": "Ravi Menon"},
    {"username": "manager1", "password": "manager123", "role": "manager", "name": "Meera Iyer"},
]
dump("users.json", users)

# ---------- catalogue ----------
WARRANTY = {"electronics": 12, "appliances": 24, "accessories": 6, "home": 6, "fashion": 0}
CATALOG = {
    "electronics": [("Smartphone X2", 18999), ("Laptop Air 14", 48999), ("Wireless Headphones H5", 3499), ("Tablet T8", 14999)],
    "appliances": [("Mixer Grinder 750W", 3299), ("Air Fryer 4L", 5499), ("Microwave 25L", 8999)],
    "accessories": [("Phone Case Pro", 499), ("Fast Charger 30W", 1299), ("Power Bank 20000mAh", 2199)],
    "home": [("Steel Water Bottle", 699), ("Non-stick Pan Set", 1899), ("Bedsheet Set", 1499)],
    "fashion": [("Running Shoes", 2799), ("Denim Jacket", 2499), ("Cotton Kurta", 1199)],
}
FIRST = ["Aarav","Diya","Karthik","Sneha","Rahul","Priya","Vikram","Ananya","Rohan","Kavya","Imran","Neha","Arjun","Pooja","Suresh"]
LAST = ["Sharma","Nair","Reddy","Gowda","Patel","Iyer","Khan","Das","Joshi","Kulkarni"]
customers = [{"customer_id": f"C{100+i}", "name": f"{FIRST[i]} {rng.choice(LAST)}",
              "email": f"{FIRST[i].lower()}{i}@example.test"} for i in range(len(FIRST))]
dump("customers.json", customers)
cid = lambda n: f"C{100+n}"

orders = []
def order(oid, cust, cat, idx, delivered_days_ago, pay="paid", delivery="delivered", price=None, placed_days_ago=None):
    name, base = CATALOG[cat][idx]
    delivered = ago(days=delivered_days_ago) if delivery == "delivered" else None
    placed = ago(days=placed_days_ago if placed_days_ago is not None else (delivered_days_ago or 0) + 4)
    wend = None
    if delivered:
        m = WARRANTY[cat]
        wend = delivered + timedelta(days=30 * m) if m else delivered + timedelta(days=30)
    orders.append({"order_id": oid, "customer_id": cust, "category": cat,
        "items": [{"name": name, "qty": 1}], "price": price or base, "payment_status": pay,
        "delivery_status": delivery, "placed_at": iso(placed),
        "delivery_date": iso(delivered) if delivered else None,
        "warranty_end_date": iso(wend) if wend else None})

# Scenario orders (fixed IDs so tests can reference them)
order("ORD-1001", cid(0), "accessories", 1, 3, price=1299)                       # S1 damaged, in window, < ₹5,000
order("ORD-1002", cid(1), "electronics", 2, 15 * 30 + 5, placed_days_ago=15 * 30 + 9)  # S2 ~15 months old, 12-mo warranty over
order("ORD-1003", cid(2), "electronics", 1, 6, price=48999)                      # S3 high value, repeat angry
# Surge orders: payment failed after deploy (S4)
SURGE_ORDERS = []
for i in range(14):
    oid = f"ORD-2{i:03d}"
    cat = rng.choice(["electronics", "fashion", "home", "accessories"])
    orders.append({"order_id": oid, "customer_id": cid(3 + i % 12), "category": cat,
        "items": [{"name": CATALOG[cat][0][0], "qty": 1}], "price": CATALOG[cat][0][1],
        "payment_status": "failed", "delivery_status": "not_shipped",
        "placed_at": iso(ago(minutes=80 - i * 5)), "delivery_date": None, "warranty_end_date": None})
    SURGE_ORDERS.append(oid)
# Filler orders to reach 40+
n = 0
while len(orders) < 46:
    cat = rng.choice(list(CATALOG)); idx = rng.randrange(len(CATALOG[cat]))
    n += 1
    order(f"ORD-3{n:03d}", cid(rng.randrange(len(FIRST))), cat, idx, rng.randint(2, 200))
dump("orders.json", orders)

# ---------- tickets ----------
tickets = []
def ticket(tid, cust, order_id, text, minutes_ago, channel="web", status="open", agent=None, priority=None):
    tickets.append({"ticket_id": tid, "customer_id": cust, "channel": channel, "text": text,
        "order_id": order_id, "created_at": iso(ago(minutes=minutes_ago)), "status": status,
        "assigned_agent": agent, "priority_hint": priority})

# S1 eligible refund
ticket("T-1001", cid(0), "ORD-1001", "The fast charger I received yesterday is cracked and does not charge. I have attached photos. Please refund.", 120, agent="agent1")
# S2 out of warranty
ticket("T-1002", cid(1), "ORD-1002", "My wireless headphones stopped working. They are about 15 months old. I want a free replacement.", 200, "app", agent="agent1")
# S3 angry repeat (third contact on ORD-1003)
ticket("T-1003a", cid(2), "ORD-1003", "My laptop has a flickering screen. Please help.", 60 * 24 * 6, status="closed")
ticket("T-1003b", cid(2), "ORD-1003", "Second time writing. Nobody replied properly about my laptop screen.", 60 * 24 * 3, status="closed")
ticket("T-1003", cid(2), "ORD-1003", "THIS IS THE THIRD TIME! Your service is a joke. Refund my laptop now or I will post this everywhere and go to consumer court.", 45, "email", agent="agent1")
# S4 payment surge, 14 tickets across ~70 minutes after the deployment
PAY_TEXTS = ["Money was deducted from my account but the order failed.", "Amount debited, no order confirmation. Please check.",
    "Payment failed on your app but my bank shows the debit.", "Charged for my order but it says payment failed. Where is my money?",
    "I paid via UPI, money gone, order not placed.", "Debited twice and the order did not go through."]
for i, oid in enumerate(SURGE_ORDERS):
    ticket(f"T-4{i:03d}", orders[3 + i]["customer_id"], oid, rng.choice(PAY_TEXTS), 75 - i * 5, rng.choice(["web", "app"]))
# S5: two tracking tickets (below surge threshold, silent service stays heartbeat-driven)
ticket("T-5001", cid(5), "ORD-3001", "Tracking page has not updated since yesterday. Where is my order?", 30, "app")
ticket("T-5002", cid(6), "ORD-3002", "Unable to see tracking for my order.", 22, "web")
# Filler tickets to reach 60+, spread over the past 3 days (never in the surge window)
FILL = [("refund", "I want to return the item, I changed my mind."), ("return", "How do I return my order? It does not fit."),
    ("delivery delay", "My order was due 2 days ago and has not arrived."), ("warranty", "The appliance is making a loud noise, still in warranty."),
    ("other", "Can you send me the invoice for my last order?"), ("other", "Do you ship to my pincode?")]
k = 0
delivered_orders = [o for o in orders if o["order_id"].startswith("ORD-3")]
while len(tickets) < 64:
    k += 1
    _, text = rng.choice(FILL)
    o = rng.choice(delivered_orders)
    ticket(f"T-6{k:03d}", o["customer_id"], o["order_id"], text, rng.randint(300, 4000), rng.choice(["web", "app", "email"]),
           status=rng.choice(["open", "closed", "closed"]),
           agent=["agent1", "agent2", None][k % 3])   # a mix, so each agent sees only their own plus the unassigned pool
dump("tickets.json", tickets)

# Malformed import sample for negative tests
with open(out / "tickets_malformed.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["ticket_id", "customer_id", "channel", "text", "order_id", "created_at"])
    w.writerow(["T-9001", "C100", "web", "Valid ticket row", "ORD-1001", iso(NOW)])
    w.writerow(["T-9002", "C101", "web", "Unknown order id", "ORD-DOES-NOT-EXIST", iso(NOW)])
    w.writerow(["T-9003", "", "web", "Missing customer", "ORD-1001", iso(NOW)])
    w.writerow(["T-9004", "C102", "web", "", "ORD-1003", "not-a-date"])

# ---------- services, deployments, metrics, heartbeats ----------
SERVICES = ["checkout-service", "payment-gateway", "order-tracking"]
deployments = [
    {"deployment_id": "DEP-001", "service": "checkout-service", "version": "3.9.2", "deployed_at": iso(ago(hours=5, minutes=10)), "owner": "commerce-team"},
    {"deployment_id": "DEP-002", "service": "payment-gateway", "version": "5.3.0", "deployed_at": iso(ago(minutes=90)), "owner": "payments-team"},  # the bad release
    {"deployment_id": "DEP-003", "service": "order-tracking", "version": "2.4.1", "deployed_at": iso(ago(hours=4)), "owner": "logistics-team"},
]
dump("deployments.json", deployments)

metrics, heartbeats = [], []
SILENT_SINCE = 25  # minutes ago: order-tracking goes quiet (S5)
for svc in SERVICES:
    for step in range(72, -1, -1):             # 6 hours, one point every 5 minutes
        m_ago = step * 5
        t = ago(minutes=m_ago)
        base = {"checkout-service": 0.8, "payment-gateway": 0.6, "order-tracking": 0.5}[svc]
        err = round(base + rng.uniform(-0.3, 0.6), 2)
        if svc == "payment-gateway" and m_ago <= 85:   # spike after DEP-002
            err = round(rng.uniform(14, 22), 2)
        if svc == "order-tracking" and m_ago < SILENT_SINCE:
            continue                                   # no data at all while silent
        metrics.append({"service": svc, "timestamp": iso(t), "error_rate_pct": err,
                        "latency_ms": int(rng.uniform(120, 260) * (2.5 if svc == "payment-gateway" and m_ago <= 85 else 1)),
                        "requests": rng.randint(900, 1400)})
    for step in range(360, -1, -1):             # heartbeat each minute
        if svc == "order-tracking" and step < SILENT_SINCE:
            continue
        heartbeats.append({"service": svc, "timestamp": iso(ago(minutes=step)), "status": "up"})
dump("metrics.json", metrics)
dump("heartbeats.json", heartbeats)

print(f"NOW={iso(NOW)} | users={len(users)} orders={len(orders)} tickets={len(tickets)} "
      f"deployments={len(deployments)} metrics={len(metrics)} heartbeats={len(heartbeats)}")
