"""Optional generative model via a local Ollama server. Returns None when disabled/unavailable,
and the caller then uses the deterministic fallback (clearly labelled in the output)."""
import json
import os
import urllib.request

from .config import LLM_PROVIDER, OLLAMA_MODEL, OLLAMA_URL


OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "25"))   # seconds; after this the labelled fallback is used


def enabled():
    return LLM_PROVIDER == "ollama"


def label():
    return f"llm:{OLLAMA_MODEL}" if enabled() else "deterministic-fallback"


def generate(prompt, system="You are a careful customer-support assistant. Use ONLY the facts provided."):
    if not enabled():
        return None
    try:
        body = json.dumps({"model": OLLAMA_MODEL, "prompt": prompt, "system": system, "stream": False, "keep_alive": "30m",
                            "options": {"num_predict": 300, "temperature": 0.2}}).encode()
        req = urllib.request.Request(f"{OLLAMA_URL}/api/generate", data=body, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=OLLAMA_TIMEOUT) as r:
            return json.loads(r.read())["response"].strip() or None
    except Exception as e:
        print(f"[llm] generation failed, using fallback: {e}")
        return None


def warm_up():
    """Load the model into memory at startup so the first real click is not slow (model loading can take a minute on CPU)."""
    if not enabled():
        return
    try:
        body = json.dumps({"model": OLLAMA_MODEL, "prompt": "ok", "stream": False, "keep_alive": "30m", "options": {"num_predict": 1}}).encode()
        req = urllib.request.Request(f"{OLLAMA_URL}/api/generate", data=body, headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=180).read()
        print(f"[llm] {OLLAMA_MODEL} warmed up")
    except Exception as e:
        print(f"[llm] warm-up failed (the template draft will be used): {e}")
