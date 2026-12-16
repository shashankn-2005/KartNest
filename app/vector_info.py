"""Show what is inside the ChromaDB vector store (the searchable index of the handbook and runbooks):

    python -m app.vector_info              # summary
    python -m app.vector_info "refund"     # also run a test search and show the top matches

The store is rebuilt by `python -m app.seed` or `python -m app.ingest`."""
import sys
from collections import Counter

from . import rag
from .config import CHROMA_DIR


def info():
    col = rag._collection()
    got = col.get(include=["metadatas", "embeddings"])
    meta = got["metadatas"]
    per_doc = Counter((m["doc_id"], m["doc_type"]) for m in meta)
    return {
        "store_folder": CHROMA_DIR, "collection": col.name, "distance": col.metadata.get("hnsw:space"),
        "embedder": rag.embedder_name(), "vector_length": len(got["embeddings"][0]) if len(got["ids"]) else 0,
        "chunks": col.count(), "per_document": dict(per_doc), "metadata_fields": sorted(meta[0]) if meta else [],
        "example_ids": got["ids"][:3],
    }


def main(argv):
    try:
        i = info()
    except Exception as e:
        print(f"No usable vector store at {CHROMA_DIR} ({type(e).__name__}). Run: python -m app.ingest")
        return 1
    print(f"Folder          {i['store_folder']}\nCollection      {i['collection']}\nSimilarity      {i['distance']}"
          f"\nEmbedder        {i['embedder']}  (each chunk becomes a list of {i['vector_length']} numbers)\nChunks          {i['chunks']}")
    for (doc_id, kind), n in i["per_document"].items():
        print(f"  {doc_id:<16} {kind:<9} {n} chunks")
    print("Stored with each chunk:", ", ".join(i["metadata_fields"]), "| chunk id example:", i["example_ids"][0])
    if argv:
        print(f"\nTop matches for: {' '.join(argv)}")
        for kind in ("handbook", "runbook"):
            for r in rag.search(" ".join(argv), doc_type=kind, k=2):
                print(f"  [{kind}] {r['label']:<24} score {r['score']:<6} {r['title']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
