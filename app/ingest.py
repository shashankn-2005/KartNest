"""Re-index the knowledge documents only (keeps tickets, incidents and the audit log):  python -m app.ingest

Drop a .md, .txt, .docx or .pdf file into docs/ and run this, then restart the server."""
from . import rag

if __name__ == "__main__":
    print("Indexed:", rag.ingest_all())
