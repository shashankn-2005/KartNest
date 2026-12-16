"""Central settings. Everything external (LLM, embedder, paths) is configurable via env vars."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = os.environ.get("KN_DB", str(ROOT / "data" / "app.db"))
CHROMA_DIR = os.environ.get("KN_CHROMA", str(ROOT / "data" / "chroma"))
DOCS_DIR = ROOT / "docs"

# Generative model (optional). "none" = deterministic fallback, "ollama" = local LLM.
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "none")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.2")

# Embeddings: auto = SBERT all-MiniLM-L6-v2 if installable/downloadable, else hashing fallback.
EMBED_BACKEND = os.environ.get("EMBED_BACKEND", "auto")  # auto | sbert | hash

# Runtime-editable settings (stored in the DB `config` table, editable by managers).
DEFAULT_CONFIG = {
    "refund_needs_approval": True,     # Handbook 3.6: EVERY refund needs Support Manager approval (set false to allow agents up to refund_limit)
    "refund_limit": 5000,              # only used when refund_needs_approval is false
    "high_value_threshold": 25000,     # Handbook 7 (E3)
    "low_confidence_threshold": 0.60,  # Handbook 10.5
    "error_rate_threshold": 5.0,       # % error rate
    "consecutive_points": 3,           # points above threshold to open an incident
    "heartbeat_gap_minutes": 5,        # silence longer than this opens an incident
    "deploy_link_window_minutes": 60,  # deployment this long before incident start is linked
    "surge_ticket_count": 5,           # tickets with same intent ...
    "surge_window_minutes": 90,        # ... inside this window form a surge
    "clock_mode": "frozen",            # frozen = demo clock fixed at seed time; real = wall clock
    "demo_now": None,
}
