"""Ticket assignment: who may assign what, and that it is audited."""


def _free_ticket(client, agent_h):
    rows = client.get("/api/tickets", headers=agent_h).json()
    t = [r for r in rows if not r["assigned_agent"] and r["status"] != "closed"][-1]
    return t["ticket_id"]


def _assign(client, headers, tid, agent):
    return client.post(f"/api/tickets/{tid}/assign", headers=headers, json={"agent": agent})


def test_agents_list_contains_only_agents(client, agent_h):
    names = [a["username"] for a in client.get("/api/agents", headers=agent_h).json()]
    assert "agent1" in names and "agent2" in names and "manager1" not in names


def test_agent_can_take_and_release_own_ticket(client, agent_h):
    tid = _free_ticket(client, agent_h)
    assert _assign(client, agent_h, tid, "agent1").json()["assigned_agent"] == "agent1"
    assert client.get(f"/api/tickets/{tid}", headers=agent_h).json()["ticket"]["assigned_agent"] == "agent1"
    assert _assign(client, agent_h, tid, None).json()["assigned_agent"] is None


def test_agent_cannot_assign_to_someone_else_or_steal(client, agent_h, mgr_h):
    from conftest import _login
    agent2_h = _login(client, "agent2", "agent123")
    tid = _free_ticket(client, agent_h)
    assert _assign(client, agent_h, tid, "agent2").status_code == 403          # agents only assign to themselves
    assert _assign(client, agent_h, tid, "agent1").status_code == 200
    assert _assign(client, agent2_h, tid, "agent2").status_code == 403         # belongs to agent1, so agent2 cannot even touch it
    assert _assign(client, agent2_h, tid, None).status_code == 403             # not theirs to release
    assert _assign(client, mgr_h, tid, "agent2").status_code == 200            # a manager can reassign
    assert _assign(client, mgr_h, tid, None).status_code == 200


def test_assign_validation(client, agent_h, mgr_h):
    tid = _free_ticket(client, agent_h)
    assert _assign(client, mgr_h, tid, "manager1").status_code == 422          # managers are not assignees
    assert _assign(client, mgr_h, tid, "nobody").status_code == 422
    assert _assign(client, mgr_h, "T-NOPE", "agent1").status_code == 404
    assert client.post(f"/api/tickets/{tid}/assign", json={"agent": "agent1"}).status_code == 401


def test_assignment_is_audited(client, agent_h, mgr_h):
    tid = _free_ticket(client, agent_h)
    _assign(client, mgr_h, tid, "agent2")
    log = client.get("/api/audit", headers=mgr_h).json()
    hit = [a for a in log if a["action"] == "ticket_assigned" and a["ref"] == tid]
    assert hit and "agent2" in hit[0]["detail"]
    _assign(client, mgr_h, tid, None)
