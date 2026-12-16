import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models.passage import Passage
from app.models.version import ProjectVersion
from app.services.seed_data import seed_database

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    seed_database(force_reset=True)

client = TestClient(app)

def get_auth_token(email: str) -> str:
    res = client.post("/api/auth/switch-demo-user", json={"email": email})
    assert res.status_code == 200
    return res.json()["access_token"]

def test_reprocess_does_not_duplicate_passages():
    token_porteur = get_auth_token("porteur@investmap.ma")

    def reprocess():
        res = client.post(
            "/api/documents/doc-smartdrop-bp-001/reprocess",
            headers={"Authorization": f"Bearer {token_porteur}"}
        )
        assert res.status_code == 200
        with SessionLocal() as db:
            return db.query(Passage.id, Passage.position, Passage.content).filter_by(
                document_id="doc-smartdrop-bp-001"
            ).order_by(Passage.position).all()

    # Les quatre extraits manuels de la démo ne constituent pas un premier découpage du PDF.
    first = reprocess()
    assert first and [r.position for r in first] == list(range(len(first)))
    assert reprocess() == first
