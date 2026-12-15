"""Test setup: isolated DB + vector store in a temp dir, offline hashing embedder, then seed once."""
import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="kn_test_")
os.environ["KN_DB"] = os.path.join(_tmp, "test.db")
os.environ["KN_CHROMA"] = os.path.join(_tmp, "chroma")
os.environ["EMBED_BACKEND"] = "hash"   # deterministic + no model download in CI
os.environ["LLM_PROVIDER"] = "none"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import seed  # noqa: E402


@pytest.fixture(scope="session")
def client():
    seed.main()
    from app.main import app
    with TestClient(app) as c:   # runs lifespan -> starts the MCP tool server
        yield c


def _login(client, user, pw):
    r = client.post("/api/login", json={"username": user, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture(scope="session")
def agent_h(client):
    return _login(client, "agent1", "agent123")


@pytest.fixture(scope="session")
def mgr_h(client):
    return _login(client, "manager1", "manager123")
