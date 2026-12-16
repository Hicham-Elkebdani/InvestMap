"""Téléchargement explicite du modèle local. Aucun document ne quitte le serveur."""
from hashlib import sha256
from pathlib import Path

import httpx

from app.services.rag_model import MODEL_DIR, REVISION


def install():
    MODEL_DIR.mkdir(exist_ok=True, parents=True)
    for name, digest in (
        ("tokenizer.json", "2c3387be76557bd40970cec13153b3bbf80407865484b209e655e5e4729076b8"),
        ("onnx/model_quint8_avx2.onnx", "98a01d88b7de996cdea58c32ca71208c09968d143798814b2ea09d3439dc334f"),
    ):
        target = MODEL_DIR / Path(name).name
        temp = target.with_suffix(".part")
        url = f"https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/resolve/{REVISION}/{name}"
        checksum = sha256()
        with httpx.stream("GET", url, timeout=120, follow_redirects=True) as response:
            if response.status_code != 200:
                raise RuntimeError(f"Téléchargement {name} refusé (HTTP {response.status_code})")
            with temp.open("wb") as f:
                for block in response.iter_bytes():
                    checksum.update(block)
                    f.write(block)
        if checksum.hexdigest() != digest:
            raise RuntimeError(f"Empreinte incorrecte pour {name}")
        temp.replace(target)
        print(f"{name} vérifié", flush=True)


if __name__ == "__main__":
    install()
