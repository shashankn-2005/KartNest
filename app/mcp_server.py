"""MCP server exposing the application tools to the agent (stdio transport).
Run by the FastAPI app as a subprocess; you can also test it with: python -m app.mcp_server
Only READ tools are exposed on purpose: no send / refund / publish / restart / rollback / deploy."""
import json
import sys

from mcp.server.fastmcp import FastMCP

from . import tools

mcp = FastMCP("kartnest-tools")


def _j(x):
    return json.dumps(x, default=str)


@mcp.tool()
def get_ticket(ticket_id: str) -> str:
    """Fetch a support ticket by id."""
    return _j(tools.get_ticket(ticket_id))


@mcp.tool()
def get_order(order_id: str) -> str:
    """Fetch an order (items, price, payment status, delivery status, warranty end date)."""
    return _j(tools.get_order(order_id))


@mcp.tool()
def get_delivery_status(order_id: str) -> str:
    """Delivery status, days since delivery, or days past the promised date."""
    return _j(tools.get_delivery_status(order_id))


@mcp.tool()
def customer_history(customer_id: str) -> str:
    """Earlier orders, refunds and tickets for a customer."""
    return _j(tools.customer_history(customer_id))


@mcp.tool()
def check_warranty(order_id: str, claim_date: str = "") -> str:
    """Check whether an order is inside its warranty period on the claim date (default: now)."""
    return _j(tools.check_warranty(order_id, claim_date or None))


@mcp.tool()
def check_refund_eligibility(ticket_id: str) -> str:
    """Apply the Support Policy Handbook rules to a ticket: decision, checks, cited sections, escalation flags."""
    return _j(tools.check_refund_eligibility(ticket_id))


@mcp.tool()
def search_handbook(query: str, k: int = 4) -> str:
    """Semantic search over the Support Policy Handbook."""
    return _j(tools.search_handbook(query, k))


@mcp.tool()
def search_runbooks(query: str, k: int = 4, group: str = "") -> str:
    """Semantic search over runbooks and past incidents. Optional group filter such as 'RB-2'."""
    return _j(tools.search_runbooks(query, k, group))


@mcp.tool()
def get_policy_section(label: str) -> str:
    """Fetch one document section by citation label, e.g. 'KN-SUP-HB-001 §3.2'."""
    return _j(tools.get_policy_section(label))


@mcp.tool()
def get_metrics(service: str, minutes: int = 360) -> str:
    """Error-rate metrics summary for a service."""
    return _j(tools.get_metrics(service, minutes))


@mcp.tool()
def get_heartbeats(service: str, minutes: int = 120) -> str:
    """Heartbeat status for a service."""
    return _j(tools.get_heartbeats(service, minutes))


@mcp.tool()
def recent_deployments(service: str = "", hours: int = 24) -> str:
    """Recent deployments, optionally for one service."""
    return _j(tools.recent_deployments(service or None, hours))


@mcp.tool()
def get_incident(incident_id: int) -> str:
    """Incident details with detection evidence."""
    return _j(tools.get_incident(incident_id))


@mcp.tool()
def ticket_cluster(incident_id: int) -> str:
    """Tickets and orders linked to an incident."""
    return _j(tools.ticket_cluster(incident_id))


def _warm_up():
    """Load the embedding model right after startup, so the first AI analysis does not wait for it."""
    try:
        from . import rag
        rag.search("refund policy", "handbook", k=1)
    except Exception as e:  # never block the tool server
        print(f"[rag] warm-up skipped: {e}", file=sys.stderr)


if __name__ == "__main__":
    import sys
    import threading
    threading.Thread(target=_warm_up, daemon=True).start()
    mcp.run()
