"""Les deux moteurs filtrent les documents avant de limiter les candidats."""
import json

from sqlalchemy import text

from app.models.document import Document
from app.models.passage import Passage
from app.services.embeddings import encode, read_vector
from app.services.rag_model import MODEL_ID

MIN_SIMILARITY = 0.40


def scope(db, project_id, version_id):
    return (db.query(Passage, Document.file_name)
            .join(Document, Document.id == Passage.document_id)
            .filter(Passage.project_id == project_id, Passage.version_id == version_id,
                    Document.project_id == project_id, Document.version_id == version_id,
                    Document.processing_status == "completed"))


def semantic_scores(db, project_id, version_id, query, limit):
    vectors = encode([query])
    if not vectors:
        return {}
    vector = vectors[0]
    if db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET LOCAL hnsw.iterative_scan = strict_order"))
        rows = db.execute(text("""
            SELECT p.id, CAST(p.embedding AS extensions.vector(384))
                   OPERATOR(extensions.<=>) CAST(:vec AS extensions.vector(384)) AS distance
              FROM investmap.passages p JOIN investmap.documents d ON d.id = p.document_id
             WHERE p.project_id = :project AND p.version_id = :version
               AND d.project_id = p.project_id AND d.version_id = p.version_id
               AND d.processing_status = 'completed'
               AND p.embedding_model IS NOT NULL AND p.embedding_model = :model
             ORDER BY distance ASC LIMIT :n
        """), dict(vec=json.dumps(vector), project=project_id, version=version_id,
                   model=MODEL_ID, n=limit))
        return {pid: 1 - distance for pid, distance in rows if distance is not None
                and 1 - distance >= MIN_SIMILARITY}
    scores = {}
    for row, _ in scope(db, project_id, version_id):
        other = read_vector(row)
        if other:
            score = sum(a * b for a, b in zip(vector, other))
            if score >= MIN_SIMILARITY:
                scores[row.id] = score
    return dict(sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))[:limit])
