"""Compléter les vecteurs manquants sans régénérer de fiche ni remplacer les passages."""
from app.database import SessionLocal
from app.models.passage import Passage
from app.models.document import Document
from app.services import seed_data  # enregistrement des modèles
from app.services.embeddings import embed_rows, read_vector


def backfill(db):
    last, total = "", 0
    while True:
        rows = (db.query(Passage).join(Document, Passage.document_id == Document.id)
                .filter(Document.project_id == Passage.project_id, Document.version_id == Passage.version_id,
                        Document.processing_status == "completed", Passage.id > last)
                .order_by(Passage.id).limit(64).with_for_update(of=Passage).all())
        if not rows:
            return total
        last = rows[-1].id
        total += embed_rows(rows)
        if any(read_vector(row) is None for row in rows):
            raise RuntimeError("Indexation incomplète, vérifier le modèle et RAG_PYTHON")
        db.commit()


if __name__ == "__main__":
    with SessionLocal() as session:
        print(f"{backfill(session)} passages vectorisés")
