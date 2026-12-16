"""Inférence locale facultative et index versionné MiniLM."""
import atexit
import json
import logging
import math
import os
import subprocess
import threading
from pathlib import Path

from app.services.rag_model import DIM, MODEL_DIR, MODEL_ID

ROOT = MODEL_DIR.parents[1]
PYTHON = Path(os.getenv("RAG_PYTHON", ROOT / ".venv/rag" /
                        ("Scripts/python.exe" if os.name == "nt" else "bin/python")))
_lock = threading.Lock()
_worker = None


@atexit.register
def stop():
    global _worker
    if _worker:
        _worker.kill()
        _worker.wait()
        _worker.stdin.close()
        _worker.stdout.close()
        _worker = None


def encode(texts):
    global _worker
    if not texts or not PYTHON.is_file() or not (MODEL_DIR / "model_quint8_avx2.onnx").is_file():
        return []
    with _lock:
        try:
            if not _worker or _worker.poll() is not None:
                stop()
                _worker = subprocess.Popen(
                    [str(PYTHON), "-B", "-u", str(Path(__file__).with_name("embed_worker.py"))],
                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="ascii",
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            timer = threading.Timer(90, _worker.kill)
            timer.start()
            try:
                _worker.stdin.write(json.dumps(texts) + "\n")
                _worker.stdin.flush()
                vectors = json.loads(_worker.stdout.readline())
            finally:
                timer.cancel()
            if len(vectors) != len(texts) or any(
                len(v) != DIM or not math.isclose(math.hypot(*v), 1, abs_tol=1e-4) for v in vectors
            ):
                raise ValueError("Invalid embeddings")
            return vectors
        except (OSError, ValueError, TypeError):
            stop()
            logging.warning("MiniLM indisponible, recherche lexicale seule")
            return []


def read_vector(row):
    try:
        data = json.loads(row.embedding_json or "null")
        if isinstance(data, dict) and data.get("model") == MODEL_ID:
            vector = data["vector"]
            if len(vector) == DIM and math.isclose(math.hypot(*vector), 1, abs_tol=1e-4):
                return vector
    except (KeyError, ValueError, TypeError):
        pass
    return None


def embed_rows(rows):
    pending = [p for p in rows if read_vector(p) is None]
    written = 0
    for offset in range(0, len(pending), 16):
        batch = pending[offset:offset + 16]
        vectors = encode([f"{p.section_title or ''}\n{p.content}".strip() for p in batch])
        if not vectors:
            break
        for row, vector in zip(batch, vectors):
            row.embedding_json = json.dumps({"model": MODEL_ID, "vector": vector})
            written += 1
    return written
