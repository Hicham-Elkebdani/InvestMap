from fastapi.testclient import TestClient
from app.main import app
from app.services.seed_data import seed_database


def test_project_operations_are_scoped_to_owner():
    seed_database(force_reset=True)
    client = TestClient(app)
    def login(name):
        token = client.post("/api/auth/login", json={"email": name + "@investmap.ma"}).json()["access_token"]
        return {"Authorization": "Bearer " + token}

    owner, investor, admin = map(login, ["porteur", "investisseur", "admin"])
    other = client.post("/api/auth/register", json={
        "email": "other@example.test", "full_name": "Autre porteur", "password": "example", "role": "porteur"
    }).json()
    stranger = {"Authorization": "Bearer " + other["access_token"]}
    draft = client.post("/api/projects", headers=owner, json={
        "title": "Privé", "sector": "Eau", "region": "Oriental"
    }).json()
    path = "/api/projects/" + draft["id"]
    for headers, expected in [({}, 401), (investor, 403), (stranger, 403)]:
        assert client.get(path, headers=headers).status_code == 403
        assert client.put(path + "/version", headers=headers, json={"summary": "Intrus"}).status_code == expected
        assert client.post(path + "/submit", headers=headers).status_code == expected
        assert client.post("/api/documents/upload", headers=headers, data={"project_id": draft["id"]},
                           files={"file": ("test.pdf", b"test")}).status_code == expected
        assert client.get("/api/admin/investors", headers=headers).status_code == expected
    assert client.get(path, headers=admin).json()["current_version"] == draft["current_version"]
    assert client.get(path, headers=owner).json()["status"] == "draft"
    assert client.put(path + "/version", headers=owner, json={"summary": "OK"}).status_code == 200
    assert client.post(path + "/submit", headers=owner).status_code == 200
    public = client.get("/api/projects/proj-smartdrop-fes-001").json()
    assert public["document"] is None and not public["current_version"]["extracted_facts"]
