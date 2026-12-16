"""RAG pipeline: ingestion -> text extraction -> chunking -> embeddings -> Chroma vector store -> semantic search.

Documents live in docs/ and can be .md, .txt, .docx or .pdf (see extract.py). Chunks follow the numbered
headings, so every chunk has a citable label such as 'KN-SUP-HB-001 §3.2'.
"""
import hashlib
import math
import re
import shutil
from pathlib import Path

import numpy as np

from .config import CHROMA_DIR, DOCS_DIR, EMBED_BACKEND
from .extract import extract_text, pick_documents

_STOP = set("a an the and or of to in on for is are was were be it this that with as at by from i my me you your we our".split())
_embedder = None


class HashEmbedder:
    """Fallback embedder (no model download): hashed unigram+bigram bag of words. Clearly weaker than SBERT."""
    name = "hashing-fallback"
    dim = 512

    def encode(self, texts):
        out = []
        for t in texts:
            v = np.zeros(self.dim, dtype=np.float32)
            toks = [w for w in re.findall(r"[a-z0-9₹§.]+", t.lower()) if w not in _STOP]
            grams = toks + [a + "_" + b for a, b in zip(toks, toks[1:])]
            for g in grams:
                h = int(hashlib.md5(g.encode()).hexdigest(), 16)
                v[h % self.dim] += 1.0
            v = np.log1p(v)
            n = np.linalg.norm(v)
            out.append((v / n if n else v).tolist())
        return out


class SbertEmbedder:
    name = "sbert-all-MiniLM-L6-v2"

    def __init__(self):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer("all-MiniLM-L6-v2")

    def encode(self, texts):
        return self.model.encode(list(texts), normalize_embeddings=True).tolist()


def get_embedder():
    global _embedder
    if _embedder is not None:
        return _embedder
    if EMBED_BACKEND in ("auto", "sbert"):
        try:
            _embedder = SbertEmbedder()
        except Exception as e:  # not installed / model not downloadable
            if EMBED_BACKEND == "sbert":
                raise
            print(f"[rag] SBERT unavailable ({type(e).__name__}); using hashing fallback embedder.")
    if _embedder is None:
        _embedder = HashEmbedder()
    return _embedder


def _collection(create=False):
    import chromadb
    from chromadb.config import Settings
    client = chromadb.PersistentClient(path=CHROMA_DIR, settings=Settings(anonymized_telemetry=False))
    name = "kartnest_" + re.sub(r"[^a-z0-9]+", "_", get_embedder().name.lower()).strip("_")[:50]
    if create:
        try:
            client.delete_collection(name)
        except Exception:
            pass
        return client.create_collection(name, metadata={"hnsw:space": "cosine"})
    return client.get_collection(name)


# ---------- extraction + chunking ----------
HEAD = re.compile(r"^(#{1,3})\s+(.*)$")
NUM = re.compile(r"^(RB-\d+|Appendix [A-Z]|\d+(?:\.\d+)?)\.?\s+(.*)$")


def chunk_text(text: str, stem: str):
    m = re.search(r"\*{0,2}Document ID:\*{0,2}\s*([A-Z0-9\-]+)", text)
    doc_id = m.group(1) if m else stem
    doc_type = "runbook" if "runbook" in stem.lower() else "handbook"
    chunks, h2, cur = [], "", None

    def flush():
        if cur and len(cur["body"].strip()) >= 20:
            chunks.append(cur)

    for line in text.splitlines():
        h = HEAD.match(line)
        if h and len(h.group(1)) >= 2:
            flush()
            level, title = len(h.group(1)), h.group(2).strip()
            if level == 2:
                h2 = title
            n = NUM.match(title)
            num = n.group(1) if n else title
            group = re.match(r"RB-\d+", h2).group(0) if re.match(r"RB-\d+", h2) else ""
            cur = {"id": f"{doc_id} §{num}", "doc_id": doc_id, "doc_type": doc_type, "section": num,
                   "title": title, "context": h2, "group": group, "body": ""}
        elif cur is not None:
            cur["body"] += line + "\n"
    flush()
    seen = set()
    uniq = []
    for c in chunks:  # make ids unique if a heading repeats
        if c["id"] in seen:
            c["id"] += "-" + hashlib.md5(c["body"].encode()).hexdigest()[:4]
        seen.add(c["id"])
        uniq.append(c)
    return uniq


def chunk_markdown(path: Path):
    """Extract any supported file (md/txt/docx/pdf) and split it into citable chunks."""
    return chunk_text(extract_text(path), Path(path).stem)


def ingest_all():
    """Rebuild the vector store from every supported file in docs/. Returns stats."""
    if Path(CHROMA_DIR).exists():
        shutil.rmtree(CHROMA_DIR, ignore_errors=True)
    col = _collection(create=True)
    chunks = []
    files = pick_documents(DOCS_DIR)
    for p in files:
        chunks += chunk_markdown(p)
    emb = get_embedder()
    texts = [f"{c['context']} > {c['title']}\n{c['body']}" for c in chunks]
    vecs = emb.encode(texts)
    col.add(ids=[c["id"] for c in chunks], documents=[c["body"].strip() for c in chunks], embeddings=vecs,
            metadatas=[{k: c[k] for k in ("doc_id", "doc_type", "section", "title", "group")} for c in chunks])
    return {"chunks": len(chunks), "embedder": emb.name, "documents": [p.name for p in files]}


def search(query, doc_type="handbook", k=4, group=None):
    col = _collection()
    where = {"doc_type": doc_type}
    if group:
        where = {"$and": [{"doc_type": doc_type}, {"group": group}]}
    k = max(1, min(k, col.count()))
    r = col.query(query_embeddings=get_embedder().encode([query]), n_results=k, where=where)
    out = []
    for i, cid in enumerate(r["ids"][0]):
        md = r["metadatas"][0][i]
        out.append({"label": cid, "title": md["title"], "text": r["documents"][0][i],
                    "score": round(1 - r["distances"][0][i], 3), "doc_type": md["doc_type"]})
    return out


def get_section(label):
    col = _collection()
    r = col.get(ids=[label])
    if not r["ids"]:
        return None
    return {"label": label, "title": r["metadatas"][0]["title"], "text": r["documents"][0]}


def embedder_name():
    return get_embedder().name
