"""An agent sees only unassigned tickets and their own. A manager sees everything. Enforced by the API, not just the UI."""
import pytest

from conftest import _login


@pytest.fixture(scope="module")
def agent2_h(client):
    return _login(client, "agent2", "agent123")


def _ids(client, headers):
    return {t["ticket_id"] for t in client.get("/api/tickets", headers=headers).json()}


def _mine(client, headers, who):
    return {t["ticket_id"] for t in client.get("/api/tickets", headers=headers).json() if t["assigned_agent"] == who}


def test_queue_shows_own_and_unassigned_only(client, agent_h, agent2_h, mgr_h):
    a1, a2, m = _ids(client, agent_h), _ids(client, agent2_h), _ids(client, mgr_h)
    assert a1 < m and a2 < m                                     # each agent sees fewer tickets than the manager
    all_rows = client.get("/api/tickets", headers=mgr_h).json()
    for t in all_rows:
        owner = t["assigned_agent"]
        assert (t["ticket_id"] in a1) == (owner in (None, "agent1"))
        assert (t["ticket_id"] in a2) == (owner in (None, "agent2"))
    assert any(t["assigned_agent"] == "agent1" for t in all_rows) and any(t["assigned_agent"] == "agent2" for t in all_rows)


@pytest.mark.parametrize("method,path,body", [
    ("get", "/api/tickets/{t}", None),
    ("post", "/api/tickets/{t}/analyze", None),
    ("post", "/api/tickets/{t}/reply", {"body": "hello"}),
    ("post", "/api/tickets/{t}/refund", {"amount": 100}),
    ("post", "/api/tickets/{t}/escalate", None),
    ("post", "/api/tickets/{t}/close", None),
    ("post", "/api/tickets/{t}/assign", {"agent": "agent2"}),
])
def test_other_agents_ticket_is_forbidden_on_every_action(client, agent_h, agent2_h, method, path, body):
    tid = sorted(_mine(client, agent_h, "agent1"))[0]
    r = getattr(client, method)(path.format(t=tid), headers=agent2_h, **({"json": body} if body is not None else {}))
    assert r.status_code == 403, (path, r.status_code, r.text)
    assert "another agent" in r.json()["detail"]


def test_owner_and_manager_can_open_it(client, agent_h, mgr_h):
    tid = sorted(_mine(client, agent_h, "agent1"))[0]
    assert client.get(f"/api/tickets/{tid}", headers=agent_h).status_code == 200
    assert client.get(f"/api/tickets/{tid}", headers=mgr_h).status_code == 200


def test_unassigned_ticket_is_open_to_every_agent(client, agent_h, agent2_h, mgr_h):
    tid = [t["ticket_id"] for t in client.get("/api/tickets", headers=mgr_h).json() if not t["assigned_agent"]][-1]
    assert client.get(f"/api/tickets/{tid}", headers=agent_h).status_code == 200
    assert client.get(f"/api/tickets/{tid}", headers=agent2_h).status_code == 200


def test_assigning_hides_the_ticket_from_the_other_agent(client, agent_h, agent2_h, mgr_h):
    tid = [t["ticket_id"] for t in client.get("/api/tickets", headers=mgr_h).json() if not t["assigned_agent"] and t["status"] != "closed"][0]
    client.post(f"/api/tickets/{tid}/assign", headers=mgr_h, json={"agent": "agent1"})
    assert tid in _ids(client, agent_h) and tid not in _ids(client, agent2_h)
    assert client.get(f"/api/tickets/{tid}", headers=agent2_h).status_code == 403
    client.post(f"/api/tickets/{tid}/assign", headers=mgr_h, json={"agent": None})      # back to the pool
    assert tid in _ids(client, agent2_h)


def test_incident_page_lists_only_visible_tickets_and_counts_the_rest(client, agent_h, agent2_h, mgr_h):
    inc = next(i for i in client.get("/api/incidents", headers=mgr_h).json() if i["service"] == "payment-gateway")
    full = client.get(f"/api/incidents/{inc['incident_id']}", headers=mgr_h).json()
    assert full["hidden_tickets"] == 0 and len(full["tickets"]) >= 5
    tid = full["tickets"][0]["ticket_id"]
    client.post(f"/api/tickets/{tid}/assign", headers=mgr_h, json={"agent": "agent1"})
    try:
        seen = client.get(f"/api/incidents/{inc['incident_id']}", headers=agent2_h).json()
        assert seen["hidden_tickets"] == 1 and tid not in {t["ticket_id"] for t in seen["tickets"]}
        assert seen["impact"] == full["impact"]                                          # the incident's size is not hidden
        assert client.post(f"/api/incidents/{inc['incident_id']}/unlink/{tid}", headers=agent2_h).status_code == 403
        mgr_view = client.get(f"/api/incidents/{inc['incident_id']}", headers=mgr_h).json()
        assert mgr_view["hidden_tickets"] == 0 and len(mgr_view["tickets"]) == len(full["tickets"])
    finally:
        client.post(f"/api/tickets/{tid}/assign", headers=mgr_h, json={"agent": None})
