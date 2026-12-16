"""Évaluation reproductible sur un dossier fictif, sans appel réseau."""
from statistics import mean
from time import perf_counter

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.database import Base
from app.models.document import Document
from app.models.passage import Passage
from app.services import seed_data
from app.services.embeddings import embed_rows
from app.services.vector_search import rerank, vector_search_service

TEXTS = {
    "overview": "Le montant du financement recherché et le budget marketing sont détaillés en annexe.",
    "growth": "Le chiffre d'affaires et le nombre de clients progressent chaque année.",
    "sales": "Chiffre d'affaires 2025 : 900 000 DH.",
    "forecast": "Chiffre d'affaires 2026 : 1 200 000 DH.",
    "funds": "Financement recherché : 500 000 DH.",
    "promotion": "Budget marketing : 30 000 DH.",
    "clients": "Nous comptons 75 clients actifs.",
    "tech": "La solution utilise des capteurs solaires.",
    "people": "Les fondateurs sont Nadia et Samir.",
    "cost": "Coût de fabrication par unité : 80 DH.",
    "district": "Implantation de l'usine à Fès.",
}
LABELS = [
    ("Quel est le montant du financement recherché ?", "funds"),
    ("Quel est le budget marketing ?", "promotion"),
    ("Quel chiffre d'affaires en 2025 ?", "sales"),
    ("Quel chiffre d'affaires en 2026 ?", "forecast"),
    ("Quel est le nombre de clients ?", "clients"),
    ("Qui sont les fondateurs ?", "people"),
    ("Quelle technologie utilise la solution ?", "tech"),
    ("Quel est le coût de fabrication ?", "cost"),
    ("Où est située l'usine ?", "district"),
]


def evaluate(db, repeats=3):
    db.add(Document(id="d", project_id="p", version_id="v", file_name="test.pdf", file_path="",
                    file_size_bytes=1, processing_status="completed"))
    rows = [Passage(id=key, document_id="d", project_id="p", version_id="v", page_number=i,
                    content=text) for i, (key, text) in enumerate(TEXTS.items(), 1)]
    indexed = embed_rows(rows)
    db.add_all(rows)
    db.flush()
    before, after, timings, extra = [], [], [], []
    for _ in range(repeats):
        for question, expected in LABELS:
            start = perf_counter()
            found = vector_search_service.search_passages(db, "p", "v", question, 5, reranking=False)
            mid = perf_counter()
            ranked = rerank(question, found)
            end = perf_counter()
            timings.append((mid - start) * 1000)
            extra.append((end - mid) * 1000)
            for results, scores in ((found, before), (ranked, after)):
                scores.append(next((1 / i for i, r in enumerate(results, 1)
                                    if r["passage_id"] == expected), 0))
    print(f"indexed={indexed} questions={len(LABELS)} repeats={repeats}")
    for name, scores in (("fusion", before), ("rerank", after)):
        print(f"{name} hit@1={scores.count(1) / len(scores):.3f} MRR@5={mean(scores):.3f}")
    print(f"fusion={mean(timings):.3f} ms extra={mean(extra):.3f} ms")


if __name__ == "__main__":
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        evaluate(db)
