import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.seed_data import seed_database

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    seed_database(force_reset=True)

client = TestClient(app)

def get_auth_token(email: str) -> str:
    res = client.post("/api/auth/switch-demo-user", json={"email": email})
    assert res.status_code == 200
    return res.json()["access_token"]

def test_reels_feed_returns_published_reels():
    res = client.get("/api/reels/feed")
    assert res.status_code == 200
    reels = res.json()
    assert len(reels) >= 2
    titles = [r["project_title"] for r in reels]
    assert any("SmartDrop" in t for t in titles)
    assert any("Argan" in t for t in titles)

def test_reels_feed_filters_by_region_and_sector():
    # Filtrer par Fès-Meknès
    res_fes = client.get("/api/reels/feed?region=Fès-Meknès")
    assert res_fes.status_code == 200
    for r in res_fes.json():
        assert r["region"] == "Fès-Meknès"
        assert "SmartDrop" in r["project_title"]

    # Filtrer par Souss-Massa
    res_souss = client.get("/api/reels/feed?region=Souss-Massa")
    assert res_souss.status_code == 200
    for r in res_souss.json():
        assert r["region"] == "Souss-Massa"
        assert "Argan" in r["project_title"]

def test_unpublished_project_reel_is_hidden():
    # Si un projet n'est pas publié, son Reel ne doit pas apparaître dans le feed public
    token_admin = get_auth_token("admin@investmap.ma")
    # Une demande de correction ne retire plus une version déjà publiée.
    try:
        client.post(
            "/api/projects/proj-smartdrop-fes-001/archive",
            headers={"Authorization": f"Bearer {token_admin}"}
        ).raise_for_status()
        res_feed = client.get("/api/reels/feed")
        titles = [r["project_title"] for r in res_feed.json()]
        assert not any("SmartDrop" in t for t in titles)
    finally:
        seed_database(force_reset=True)
