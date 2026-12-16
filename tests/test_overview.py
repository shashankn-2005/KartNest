"""The Overview dashboard reads recorded data only, and judges heartbeats against the app's own clock."""


def test_overview_requires_login(client):
    assert client.get("/api/overview").status_code == 401


def test_overview_reports_each_service_with_the_app_clock(client, agent_h):
    d = client.get("/api/overview", headers=agent_h).json()
    assert {s["service"] for s in d["services"]} == {"checkout-service", "payment-gateway", "order-tracking"}
    assert d["heartbeat_gap_minutes"] == 5 and d["clock_now"]
    assert client.get("/api/status", headers=agent_h).json()["clock_now"] == d["clock_now"]   # same (frozen) demo clock


def test_overview_matches_the_incident_logic(client, agent_h):
    """order-tracking is the silent service, the others have fresh heartbeats, so the UI can classify them correctly."""
    from datetime import datetime
    d = client.get("/api/overview", headers=agent_h).json()
    now = datetime.fromisoformat(d["clock_now"].replace("Z", ""))
    gap = {s["service"]: (now - datetime.fromisoformat(s["heartbeat"]["timestamp"].replace("Z", ""))).total_seconds() / 60 for s in d["services"]}
    assert gap["order-tracking"] > d["heartbeat_gap_minutes"]
    assert gap["checkout-service"] <= d["heartbeat_gap_minutes"] and gap["payment-gateway"] <= d["heartbeat_gap_minutes"]


def test_overview_exposes_clock_mode_for_the_demo_clock_label(client, agent_h):
    d = client.get("/api/overview", headers=agent_h).json()
    assert d["clock_mode"] in ("frozen", "real")
